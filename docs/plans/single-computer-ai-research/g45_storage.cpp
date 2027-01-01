// G45 only. CPython 3.12, installed torch 2.14 CPU binding, GIL held.
#include <Python.h>
#include <torch/csrc/autograd/python_variable.h>
#include <algorithm>
#include <array>
#include <cstdint>
#include <limits>
#include <new>
#include <vector>

namespace {
constexpr int groups = 7;
constexpr Py_ssize_t limit = 200000;
using Address = std::uintptr_t;
struct Span {
    Address start;
    Address end;
    int group;
};

PyObject* inspect_groups(PyObject* batch) {
    if (!PyTuple_CheckExact(batch) || PyTuple_GET_SIZE(batch) != groups) {
        return PyErr_Format(PyExc_TypeError, "Expected a tuple of seven groups.");
    }
    Py_ssize_t count = 0;
    for (int g = 0; g < groups; ++g) {
        auto* values = PyTuple_GET_ITEM(batch, g);
        if (!PyList_CheckExact(values)) {
            return PyErr_Format(PyExc_TypeError, "Expected a list per group.");
        }
        if (PyList_GET_SIZE(values) > limit - count) {
            return PyErr_Format(PyExc_ValueError, "Too many tensors.");
        }
        count += PyList_GET_SIZE(values);
    }

    std::vector<Span> spans;
    spans.reserve(count);
    for (int g = 0; g < groups; ++g) {
        auto* values = PyTuple_GET_ITEM(batch, g);
        for (Py_ssize_t i = 0; i < PyList_GET_SIZE(values); ++i) {
            auto* item = PyList_GET_ITEM(values, i);
            if (!THPVariable_CheckExact(item)) {
                return PyErr_Format(PyExc_TypeError, "Expected an exact Tensor or Parameter.");
            }
            const auto& t = THPVariable_Unpack(item);
            if (!t.defined() || !t.device().is_cpu() || t.layout() != at::kStrided ||
                t.is_nested() || !t.has_storage()) {
                return PyErr_Format(PyExc_ValueError, "Expected strided CPU storage.");
            }
            const auto& storage = t.storage();
            const auto size = storage.nbytes();
            if (!size) continue;
            const auto start = reinterpret_cast<Address>(storage.data());
            if (!start || size > std::numeric_limits<Address>::max() - start) {
                return PyErr_Format(PyExc_ValueError, "Invalid storage range.");
            }
            spans.push_back({start, start + size, g});
        }
    }

    // Prefix g covers all groups through g. Each end is at least as far as
    // the preceding one. Differences of union sizes assign shared bytes once.
    std::sort(spans.begin(), spans.end(), [](const Span& a, const Span& b) {
        return a.start < b.start;
    });
    std::array<Address, groups> ends{}, sizes{};
    for (const auto& span : spans) {
        for (int i = span.group; i < groups; ++i) {
            if (span.end <= ends[i]) break;
            sizes[i] += span.end - std::max(ends[i], span.start);
            ends[i] = span.end;
        }
    }
    auto* output = PyTuple_New(groups);
    if (!output) return nullptr;
    for (int i = 0; i < groups; ++i) {
        auto* value = PyLong_FromSize_t(sizes[i] - (i ? sizes[i - 1] : 0));
        if (!value) {
            Py_DECREF(output);
            return nullptr;
        }
        PyTuple_SET_ITEM(output, i, value);
    }
    return output;
}

PyObject* read_batch(PyObject*, PyObject* batch) noexcept {
    try {
        return inspect_groups(batch);
    } catch (const std::bad_alloc&) {
        return PyErr_NoMemory();
    } catch (...) {
        return PyErr_Format(PyExc_RuntimeError, "Cannot read CPU tensor storage.");
    }
}

PyMethodDef methods[] = {
    {"read", read_batch, METH_O, "Return unique storage bytes per priority group."},
    {nullptr, nullptr, 0, nullptr}
};
PyModuleDef module = {PyModuleDef_HEAD_INIT, "_g45_storage", nullptr, -1, methods};
}  // namespace

PyMODINIT_FUNC PyInit__g45_storage() {
    return PyModule_Create(&module);
}
