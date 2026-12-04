"""Builds the avatar-lab Colab notebooks (plain JSON, no nbformat needed).
    python avatar_lab/colab/make_notebooks.py
Notebooks never contain anyone's photo: the user uploads it inside Colab at run time."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def nb(cells):
    out = []
    for kind, src in cells:
        c = {"cell_type": kind, "metadata": {}, "source": src.strip("\n").splitlines(keepends=True)}
        if kind == "code":
            c.update({"execution_count": None, "outputs": []})
        out.append(c)
    return {"cells": out, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4", "provenance": []},
                                       "kernelspec": {"display_name": "Python 3", "name": "python3"}},
            "nbformat": 4, "nbformat_minor": 0}


PHOTO_BASELINE = [
    ("markdown", """
# Avatar lab 01 — photo → 3D avatar: BASELINE (GAGAvatar, NeurIPS'24)
Goal: see exactly where today's best *released fast* method breaks on **your** photo, so our method targets it.

**Before you run:**
1. `Runtime → Change runtime type → T4 GPU`.
2. GAGAvatar uses the FLAME face model. Register and accept the licence at https://flame.is.tue.mpg.de
   (free, research/evaluation use). This is a **research baseline only** — our own product uses
   commercial-safe models (FLAME 2023 Open / Google GNM Head).
3. Run cells top to bottom. Install takes ~20–30 min the first time (PyTorch3D is compiled).

Outputs: `reenact.mp4` (your photo driven by a talking demo video) and `turntable.mp4` (head turned −90°…+90°),
plus `strip.jpg` with the angles side by side. Download `results.zip` at the end and send it back.
"""),
    ("code", """
!nvidia-smi --query-gpu=name,memory.total --format=csv
import sys, torch; print(sys.version); print("torch", torch.__version__, "cuda", torch.version.cuda, torch.cuda.is_available())
"""),
    ("code", """
# 1) code + dependencies  (~20-30 min: PyTorch3D compiles from source)
%cd /content
!git config --global url."https://github.com/".insteadOf "git@github.com:"
!git clone --recurse-submodules https://github.com/xg-chu/GAGAvatar.git
!pip -q install av face-alignment onnx2torch lmdb omegaconf lightning rich "tqdm>=4.66" ninja fvcore iopath
!pip -q install --no-build-isolation "git+https://github.com/facebookresearch/pytorch3d.git@stable"
!git clone --recurse-submodules https://github.com/xg-chu/diff-gaussian-rasterization.git /content/dgr32
!pip -q install --no-build-isolation /content/dgr32
import pytorch3d, diff_gaussian_rasterization_32d; print("pytorch3d", pytorch3d.__version__, "| 32-d rasterizer OK")
"""),
    ("code", """
# 2) model + tracker resources — set to True ONLY after registering at https://flame.is.tue.mpg.de
I_REGISTERED_AND_ACCEPT_THE_FLAME_LICENSE = False
assert I_REGISTERED_AND_ACCEPT_THE_FLAME_LICENSE, "Register at https://flame.is.tue.mpg.de first, then set this to True."
%cd /content/GAGAvatar
!mkdir -p assets demos
!wget -q https://huggingface.co/xg-chu/GAGAvatar/resolve/main/assets/FLAME_with_eye.pt -O assets/FLAME_with_eye.pt
!wget -q https://huggingface.co/xg-chu/GAGAvatar/resolve/main/assets/canonical.obj -O assets/canonical.obj
!wget -q https://huggingface.co/xg-chu/GAGAvatar/resolve/main/assets/GAGAvatar.pt -O assets/GAGAvatar.pt
!wget -q https://huggingface.co/xg-chu/GAGAvatar/resolve/main/demos.tar -O demos.tar && tar -xf demos.tar -C demos/ && rm demos.tar
%cd /content/GAGAvatar/gagavatar/libs/GAGAvatar_track
!mkdir -p assets && wget -q https://huggingface.co/xg-chu/GAGAvatar_track/resolve/main/track_resources.tar -O track_resources.tar && tar -xf track_resources.tar -C assets/ && rm track_resources.tar
%cd /content/GAGAvatar
!ls assets demos demos/drivers | head -40
"""),
    ("code", """
# 3) upload YOUR photo (stays in this Colab session only)
from google.colab import files
import shutil, os
up = files.upload()
name = next(iter(up))
os.makedirs("/content/in", exist_ok=True)
shutil.move(name, "/content/in/me.jpg")
print("uploaded", name)
"""),
    ("code", """
# 4) baseline A: your photo driven by a talking demo video
%cd /content/GAGAvatar
import glob
drivers = sorted(glob.glob("demos/drivers/*"))
print("drivers:", drivers)
drv = next((d for d in drivers if "obama" in d), drivers[0])
!python inference.py -d {drv} -i /content/in/me.jpg
!ls -la render_results/GAGAvatar
"""),
    ("code", """
# 5) baseline B: head-turn sweep -90°..+90° with a neutral expression (where does 3D consistency break?)
%cd /content/GAGAvatar
import sys, torch, torchvision, numpy as np
sys.path.insert(0, "/content/GAGAvatar")
import inference as I
from gagavatar.data import DriverData
from gagavatar.libs.GAGAvatar_track.engines import CoreEngine as TrackEngine
dev = "cuda"
rt = I.load_runtime("./assets/GAGAvatar.pt", dev)
model = rt.model
feat = I.get_tracked_results("/content/in/me.jpg", TrackEngine(focal_length=12.0, device=dev))
ds = DriverData(drv, feat, rt.config.point_plane_size)
batch = I.move_to_device(next(iter(torch.utils.data.DataLoader(ds, batch_size=1))), dev)
angles = np.concatenate([np.linspace(0, 90, 46), np.linspace(90, -90, 91), np.linspace(-90, 0, 46)])
frames, strip = [], []
with torch.no_grad():
    for a in angles:
        batch["t_transform"] = I.build_camera(float(a), batch["t_transform"])
        img = model.forward_expression(batch)["sr_gen_image"].clamp(0, 1)[0].cpu()
        frames.append(img)
        if int(a) in (-90, -60, -30, 0, 30, 60, 90) and len(strip) < 7 and abs(a - round(a)) < 1e-6:
            strip.append(img)
vid = (torch.stack(frames) * 255).to(torch.uint8).permute(0, 2, 3, 1)
I.write_video("/content/turntable.mp4", vid, fps=25)
torchvision.utils.save_image(torchvision.utils.make_grid(strip, nrow=len(strip), padding=4), "/content/strip.jpg")
print("turntable.mp4 + strip.jpg written")
"""),
    ("code", """
# 6) look + download
from IPython.display import Image, display
display(Image("/content/strip.jpg", width=1400))
!mkdir -p /content/results && cp render_results/GAGAvatar/* /content/results/ 2>/dev/null; cp /content/turntable.mp4 /content/strip.jpg /content/results/
!cp -r render_results/tracked /content/results/ 2>/dev/null; cd /content && zip -qr results.zip results && ls -la results
from google.colab import files
files.download("/content/results.zip")
"""),
]

if __name__ == "__main__":
    p = os.path.join(HERE, "01_photo_baseline_gagavatar.ipynb")
    json.dump(nb(PHOTO_BASELINE), open(p, "w", encoding="utf-8"), indent=1)
    print("wrote", p)
    from nb_video_studio import VIDEO_STUDIO
    p = os.path.join(HERE, "02_video_studio_shot.ipynb")
    json.dump(nb(VIDEO_STUDIO), open(p, "w", encoding="utf-8"), indent=1)
    print("wrote", p)
