"""Local-only project picker. Each window serves at most one authenticated project at a time."""
import hashlib
import json
import os
from pathlib import Path
import threading
import webbrowser

from . import check, desktop_git, folder, local


def create_project(directory, name):
    """Keep the Git root separate from the strict project folder."""
    root = Path(directory).absolute()
    if root.is_symlink() or (root.exists() and (not root.is_dir() or any(root.iterdir()))):
        raise ValueError('Choose an empty directory for the new repository.')
    project = root / 'project'
    folder.create(project, name.strip(), '..')
    desktop_git.initialize(root)
    return project


def validate(project):
    report = check.check_folder(project, code=False)
    if not report.ok:
        raise ValueError('\n'.join(f'{item.path} {item.pointer}  {item.message}'
                                   for item in report.problems if item.severity == 'error')[:1500])
    return report.project


def _library_snapshot(path):
    """Capture a locally selected map and its study count in one read."""
    from . import research_collection

    path = Path(path).absolute()
    try:
        raw = folder.read_relative(path.parent, path.name, research_collection.MAP_LIMIT)
        data = research_collection._load(raw)
        if not data['studies']:
            raise ValueError('Empty library')
        # Keep the map data. Offline report and source links have no meaning on the server.
        for study in data['studies']:
            study.pop('report', None)
            for model in study['models']:
                model.pop('source', None)
                model.pop('fields', None)
        snapshot = json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
        return snapshot, len(data['studies'])
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, folder.Unsafe):
        return b'', 0  # An unavailable library must not block opening the live project.


class _Library:
    """Only the local picker can replace a snapshot. HTTP reads never access the file."""

    def __init__(self, path):
        self.path = Path(path).absolute()
        self.data, self.count = _library_snapshot(self.path)

    def reload(self):
        data, count = _library_snapshot(self.path)
        if not count:
            raise ValueError('Cannot read this library. Check the selected JSON file. The open Map is unchanged.')
        self.data, self.count = data, count

    def read(self):
        return self.data


class Workspace:
    """A private loopback server with the same access, project worker and handlers as app.py."""
    def __init__(self, directory, *, research_library=None):
        from app import ThreadingHTTPServer, make_handler
        from .host import ProjectHost

        self.directory = Path(directory).resolve()
        self.document = validate(self.directory)
        code = (self.directory / self.document.get('code_root', '.')).resolve()
        home = Path(local.projects_home()).resolve()
        if home.is_relative_to(code) or home.is_relative_to(self.directory):
            raise ValueError('Choose a project home outside the code and project directories.')
        identity = hashlib.sha256(os.fsencode(self.directory)).hexdigest()
        catalog = home / 'desktop' / identity
        catalog.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.library = _Library(research_library) if research_library is not None else None
        library = self.library.read if self.library else None
        self.host = ProjectHost(catalog, self.directory)
        try:
            self.server = ThreadingHTTPServer(('127.0.0.1', 0),
                                              make_handler(self.host, desktop_library=library))
            self.url = f'http://127.0.0.1:{self.server.server_port}/'
            self.start_page = self.url + ('?library=1#map' if library is not None else '#overview')
            self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
            self.thread.start()
        except BaseException:
            if hasattr(self, 'server'):
                self.server.server_close()
            self.host.close()
            raise

    @property
    def library_count(self):
        return self.library.count if self.library else 0

    def login_code(self):
        # Only the local desktop button requests a single-use code. It never travels in a URL.
        return self.host.access._local_owner_token()

    def close(self):
        try:
            self.server.shutdown()
            self.thread.join()
            self.server.server_close()
        finally:
            self.host.close()


class Picker:
    def __init__(self, window, *, research_map=None, research_library=None):
        from tkinter import StringVar, filedialog, messagebox, simpledialog, ttk

        self.window, self.workspace = window, None
        self.research_library = research_library
        self.research_map = Path(research_map).absolute() if research_map is not None else None
        self.files, self.dialog, self.questions = filedialog, messagebox, simpledialog
        window.title('Tuldok · Research projects')
        window.minsize(570, 360)
        window.protocol('WM_DELETE_WINDOW', self.quit)
        panel = ttk.Frame(window, padding=26)
        panel.pack(fill='both', expand=True)
        self.title = StringVar(value='Research projects')
        self.location = StringVar(value='Create a Git project in an empty folder or open the folder containing tuldok.json.')
        self.library = StringVar()
        self.discovery = StringVar()
        self.discovering = False
        self.code = StringVar()
        self.status = StringVar(value='Start the local database before opening a project.')
        ttk.Label(panel, textvariable=self.title, font=('TkDefaultFont', 18, 'bold'), wraplength=530).pack(anchor='w')
        ttk.Label(panel, textvariable=self.location, wraplength=530).pack(anchor='w', pady=(8, 16))
        self.buttons = {}

        def actions(*items):
            row = ttk.Frame(panel)
            row.pack(fill='x', pady=4)
            for name, title, action in items:
                button = ttk.Button(row, text=title, command=lambda callback=action: self.perform(callback))
                button.pack(side='left', padx=(0, 8))
                self.buttons[name] = button

        actions(('new', 'New project…', self.new), ('open', 'Open project…', self.open),
                ('close', 'Close project', self.close))
        actions(('library', 'Choose research library…', self.choose_library),
                ('detach', 'Clear selection', self.clear_library),
                ('reload', 'Reload library', self.reload_library))
        ttk.Label(panel, textvariable=self.library, wraplength=530).pack(anchor='w')
        ttk.Label(panel, textvariable=self.discovery, wraplength=530).pack(anchor='w')
        if self.research_map is not None:
            actions(('map', 'Open research map', self.open_map))
            ttk.Label(panel, text=f'Saved HTML · {self.research_map}', wraplength=530).pack(anchor='w')
        actions(('browser', 'Open workspace', self.browser), ('login', 'Get sign-in code', self.login))
        self.entry = ttk.Entry(panel, textvariable=self.code, state='readonly', width=53)
        self.entry.pack(anchor='w', fill='x', pady=4)
        ttk.Label(panel, text='Copy the single-use code into Session in your browser. It expires in ten minutes.',
                  wraplength=530).pack(anchor='w')
        ttk.Separator(panel).pack(fill='x', pady=16)
        actions(('commit', 'Commit saved changes…', self.commit))
        actions(('snapshot', 'Export snapshot…', lambda: self.export(current_only=True)),
                ('export', 'Export Git history…', self.export))
        ttk.Label(panel, textvariable=self.status, wraplength=530).pack(anchor='w', pady=(12, 0))
        self.refresh()

    def refresh(self):
        selected = self.research_library is not None
        if self.workspace:
            count = self.workspace.library_count
            label = '1 study' if count == 1 else f'{count} studies'
            if not count:
                label = 'Library unavailable' if selected else 'No library selected'
            hint = f'{label} · Close the project to change libraries.'
        else:
            hint = 'Opens in Map with your next project.' if selected else 'Optional · Browse other studies in Map.'
        self.library.set(f'{hint}\n{self.research_library}' if selected else hint)
        for name, button in self.buttons.items():
            if name == 'reload':
                enabled = self.workspace is not None and selected and not self.discovering
            elif name in ('library', 'detach'):
                enabled = self.workspace is None and not self.discovering and (name != 'detach' or selected)
            elif name in ('new', 'open'):
                enabled = self.workspace is None
            else:
                enabled = name == 'map' or self.workspace is not None
            button.configure(state='normal' if enabled else 'disabled')

    def discover(self, scan):
        """Run one launcher-supplied refresh, keeping Tk and the workspace on the main thread."""
        from concurrent.futures import ThreadPoolExecutor

        if self.discovering or self.research_library is None:
            raise ValueError('Select one research library and wait for any previous scan to finish.')
        executor = ThreadPoolExecutor(max_workers=1)
        try:
            future = executor.submit(scan)
        finally:
            executor.shutdown(wait=False)
        self.discovering = True
        self.discovery.set('Looking for studies… You can work with the saved Map now.')
        self.refresh()

        def poll():
            if not future.done():
                self.window.after(150, poll)
                return
            self.discovering = False
            try:
                result = future.result()
                count = result['studies']
                changed = any(result.get(key) for key in ('added', 'updated', 'linked'))
            except Exception as error:
                self.discovery.set(f'Library scan failed. {str(error)[:180] or type(error).__name__}')
            else:
                label = '1 study' if count == 1 else f'{count} studies'
                if not changed and (not self.workspace or self.workspace.library_count == count):
                    action = 'No changes found.'
                elif self.workspace:
                    action = 'Choose Reload library to use this copy.'
                else:
                    action = 'The next project will use this copy.'
                self.discovery.set(f'Scan complete · {label}. {action}')
            self.refresh()

        self.window.after(150, poll)

    def reload_library(self):
        self.workspace.library.reload()
        self.discovery.set('Library loaded. Save browser edits, then refresh the browser to see the updated Map.')

    def choose_library(self):
        path = self.files.askopenfilename(parent=self.window, title='Choose a research library',
                                          filetypes=[('Tuldok research map', '*.json')])
        if path:
            candidate = Path(path).absolute()
            _, count = _library_snapshot(candidate)
            if not count:
                raise ValueError('Choose a regular Tuldok research map JSON file up to 8 MiB with at least one study.')
            self.research_library = candidate
            self.discovery.set('')

    def clear_library(self):
        self.research_library = None
        self.discovery.set('')

    def perform(self, action):
        try:
            action()
        except Exception as error:
            self.dialog.showerror('Tuldok', str(error)[:1500] or type(error).__name__, parent=self.window)
        finally:
            self.refresh()

    def new(self):
        directory = self.files.askdirectory(title='Choose an empty directory for the Git repository')
        if directory:
            name = self.questions.askstring('New project', 'Project name', parent=self.window)
            if name is not None:
                self.start(create_project(directory, name))

    def open(self):
        path = self.files.askopenfilename(title='Open a project manifest', filetypes=[('Tuldok project', 'tuldok.json')])
        if path:
            if Path(path).name != folder.PROJECT_FILE:
                raise ValueError('Choose the project’s tuldok.json file.')
            self.start(Path(path).parent)

    def start(self, project):
        self.workspace = Workspace(project, research_library=self.research_library)
        self.title.set(self.workspace.document['name'])
        self.location.set(str(self.workspace.directory))
        self.status.set('Workspace ready at ' + self.workspace.start_page + ' · Keep this window open while working.')
        self.refresh()

    def open_map(self):
        """Open only the page chosen by the local launcher. Project content cannot supply a URL."""
        path = self.research_map
        if path.suffix.lower() != '.html' or path.is_symlink() or not path.is_file():
            raise ValueError(f'Choose a trusted local .html file for the research map. Cannot open {path}')
        if not webbrowser.open_new_tab(path.as_uri()):
            self.status.set(f'Open this saved map in your browser · {path}')

    def browser(self):
        if not webbrowser.open(self.workspace.start_page):
            self.status.set('Open ' + self.workspace.start_page + ' in your browser.')

    def login(self):
        self.code.set(self.workspace.login_code())
        self.entry.focus_set()
        self.entry.selection_range(0, 'end')
        current = self.code.get()
        self.window.after(600000, lambda: self.code.set('') if self.code.get() == current else None)

    def commit(self):
        project = self.workspace.directory
        validate(project)
        reviewed = desktop_git.project_changes(project)
        if not reviewed:
            self.status.set('No saved project changes. Save your edits in the browser first.')
            return
        changes = '\n'.join(('Delete ' if digest is None else 'Save ') + path for path, digest in reviewed)
        if len(reviewed) > 20 or len(changes) > 1000:
            raise ValueError('Review and commit this large change set in your Git client.')
        message = self.questions.askstring('Review saved files', changes + '\n\nCommit message', parent=self.window)
        if message:
            revision = desktop_git.commit_project(project, reviewed, message)
            self.status.set('Recorded ' + revision[:12] + '. Source files outside the project folder use your Git client.')

    def review_export(self, revision, text, current_only):
        from tkinter import Toplevel, ttk
        from tkinter.scrolledtext import ScrolledText

        dialog = Toplevel(self.window)
        dialog.title('Export snapshot' if current_only else 'Export Git history')
        dialog.transient(self.window)
        panel = ttk.Frame(dialog, padding=16)
        panel.pack(expand=True, fill='both')
        ttk.Label(panel, text='Review what travels · ' + revision[:12],
                  font=('TkDefaultFont', 14, 'bold')).pack(anchor='w', pady=(0, 10))
        review = ScrolledText(panel, wrap='word', width=78, height=21, padx=10, pady=8)
        review.insert('1.0', text)
        review.configure(state='disabled')
        review.pack(expand=True, fill='both')
        ttk.Label(panel, text='Save the bundle outside the repository.').pack(anchor='w', pady=10)
        accepted = False

        def confirm():
            nonlocal accepted
            accepted = True
            dialog.destroy()

        proceed = ttk.Button(panel, text='Choose destination…', command=confirm)
        proceed.pack(side='right')
        cancel = ttk.Button(panel, text='Cancel', command=dialog.destroy)
        cancel.pack(side='right', padx=8)
        dialog.bind('<Escape>', lambda event: dialog.destroy())
        dialog.wait_visibility()
        dialog.grab_set()
        cancel.focus_set()
        self.window.wait_window(dialog)
        return accepted

    def export(self, *, current_only=False):
        review = desktop_git.review_export(self.workspace.directory, current_only=current_only)
        revision, warnings = review['revision'], review['warnings']
        if not self.review_export(revision, review['inventory'], current_only):
            return
        path = self.files.asksaveasfilename(title='Export a Git bundle', defaultextension='.bundle')
        if path:
            desktop_git.bundle(self.workspace.directory, path, current_only=current_only, reviewed_revision=revision)
            self.status.set('Git verified ' + path + ('. Review reconstruction warnings.' if warnings else
                                                      '. Use git clone on this bundle.'))

    def close(self):
        if self.workspace and not self.dialog.askokcancel('Close project',
                'Save browser edits first. Closing stops the worker, cancels running work and stops served models.'):
            return False
        if self.workspace:
            self.workspace.close()
            self.workspace = None
            self.code.set('')
            self.title.set('Research projects')
            self.location.set('Create a project or open an existing tuldok.json.')
            self.status.set('Project closed.')
            if not self.discovering:
                self.discovery.set('')
            self.refresh()
        return True

    def quit(self):
        if self.close():
            self.window.destroy()


def main(*, research_map=None, research_library=None, refresh_from=None):
    import tkinter
    window = tkinter.Tk()
    picker = Picker(window, research_map=research_map, research_library=research_library)
    if refresh_from is not None:
        from . import research_collection
        picker.discover(lambda: research_collection.refresh(research_library, [refresh_from], branches=True))
    window.mainloop()


if __name__ == '__main__':
    main()
