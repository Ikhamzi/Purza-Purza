"""Re-voice Purza episodes with OmniVoice (VoiceStudio's default engine).

Each line is generated at exactly its old duration (from timings.json), so the
animation, lip-sync and burned-in captions stay in sync. Output: voice_ov.wav
(48 kHz mono) in each episode folder.

Usage:
  python revoice.py design OUT.wav            # make reference take(s) for the voice
  python revoice.py EP_FOLDER [EP_FOLDER...]  # re-voice episodes (needs ref.wav + ref.txt)
"""
import json, os, re, sys
import numpy as np, soundfile as sf, torch

torch.set_num_threads(2)
HERE = os.path.dirname(os.path.abspath(__file__))
REF_WAV, REF_TXT = f"{HERE}/ov_ref/ref.wav", f"{HERE}/ov_ref/ref.txt"
SPELL = {"120°C": "एक सौ बीस डिग्री"}
DESIGN = "female, young adult, high pitch, indian accent"
SR = 24000

_model = None
def model():
    global _model
    if _model is None:
        from omnivoice import OmniVoice
        _model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map="cpu", dtype=torch.float32)
    return _model

def tag(line, i, n):
    """Light expression tags OmniVoice understands. Hooks get surprise, outros a laugh."""
    t = line["hi"]
    for a, b in SPELL.items():
        t = t.replace(a, b)
    shot = (line.get("shot") or "").lower()
    if i == 0 or shot in ("hook", "question"):
        t = "[surprise-oh] " + t
    elif i == n - 1 or shot in ("outro", "cta"):
        t = "[laughter] " + t
    if "?" in t and "[surprise" not in t:
        t = t.replace("?", "? [question-ah]", 1)
    return t

def gen(text, dur, seed=7):
    m = model()
    kw = dict(text=text, language="hi", duration=float(dur), seed=seed, num_step=32)
    if os.path.exists(REF_WAV):
        kw.update(ref_audio=REF_WAV, ref_text=open(REF_TXT, encoding="utf-8").read().strip())
    else:
        kw.update(instruct=DESIGN)
    a = m.generate(**kw)[0]
    return a.squeeze().float().cpu().numpy()

def fit(a, dur):
    n = int(round(dur * SR))
    return a[:n] if len(a) >= n else np.pad(a, (0, n - len(a)))

def revoice(folder):
    lines = json.load(open(f"{folder}/script.json", encoding="utf-8"))["lines"]
    tim = json.load(open(f"{folder}/timings.json"))
    total = tim["total"]
    out = np.zeros(int(round((total + 0.5) * SR)), dtype=np.float32)
    for i, (l, s) in enumerate(zip(lines, tim["sentences"])):
        dur = s["end"] - s["start"]
        a = fit(gen(tag(l, i, len(lines)), dur), dur)
        a = a / max(1e-4, np.abs(a).max()) * 0.9
        k = int(round(s["start"] * SR))
        out[k:k + len(a)] = a
        print(f"  {os.path.basename(folder)} line {i+1}/{len(lines)} {dur:.1f}s", flush=True)
    sf.write(f"{folder}/voice_ov24.wav", out, SR)
    os.system(f'ffmpeg -y -v error -i "{folder}/voice_ov24.wav" -ar 48000 -ac 1 "{folder}/voice_ov.wav" && rm "{folder}/voice_ov24.wav"')
    print("DONE", folder, flush=True)

if __name__ == "__main__":
    if sys.argv[1] == "design":
        text = "[surprise-oh] अरे वाह! ये तो कमाल हो गया! चलो, पुर्ज़े-पुर्ज़े खोलकर देखते हैं कि ये काम कैसे करता है।"
        for seed in (1, 2, 3, 4):
            a = gen(text, 6.5, seed)
            sf.write(sys.argv[2].replace(".wav", f"_{seed}.wav"), a, SR)
            print("take", seed)
    else:
        for f in sys.argv[1:]:
            if os.path.exists(f"{f}/voice_ov.wav"):
                print("skip", f); continue
            revoice(f)
