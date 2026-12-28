"""Held-out sound observations and controls."""
import wave
import torch


def evaluate(module, net, cfg, out):
    notes = torch.tensor(module.HELD)
    b = torch.linspace(0.1, 0.9, len(notes))
    generated, target = net(notes, b), module.reference(notes, b)
    peaks = torch.fft.rfft(generated).abs().argmax(1)
    error = (generated-target).norm(dim=1) / target.norm(dim=1)
    # Include half a second of silence after each note.
    sequence = torch.nn.functional.pad(generated, (0, module.RATE//2)).flatten()
    pcm = (sequence.clamp(-1, 1)*32767).round().short().numpy().astype('<i2')
    with wave.open(str(out / 'notes.wav'), 'wb') as stream:
        stream.setparams((1, 2, module.RATE, 0, 'NONE', 'PCM'))
        stream.writeframes(pcm.tobytes())
    expected = module.frequency(notes)*module.LENGTH/module.RATE
    return {f'note-{note}': dict(relative=float(error[i]), pitch=float(abs(peaks[i] - expected[i]) <= 1))
            for i, note in enumerate(module.HELD)}
