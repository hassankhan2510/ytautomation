"""Cells for notebook 02 — webcam clip -> 9:16 studio shot (imported by make_notebooks.py)."""

VIDEO_STUDIO = [
    ("markdown", """
# Avatar lab 02 — webcam clip → 9:16 studio shot (new background, better light, cleaner face)
Runs on **Colab free T4**. Your video is uploaded into this session only.

Pipeline: Robust Video Matting (ResNet-50, temporally stable cut-out) → Real-ESRGAN (sharpness, via spandrel) →
GFPGAN v1.4 on the aligned face, blended at 60% (you, not a filter) → soft key light + crimson rim light + light wrap
→ Cohort Zero backdrop (or your own image) → grade → cleaned audio. Output: `studio_clip.mp4` + `before_after.jpg`.

`Runtime → Change runtime type → T4 GPU`, then run the cells top to bottom (~5 min install, ~1–2 min per 5 s).
"""),
    ("code", """
!nvidia-smi --query-gpu=name,memory.total --format=csv
# 1) install (~2 min) — no basicsr (it no longer builds on Colab's Python): spandrel loads the models
!pip -q install spandrel
!mkdir -p /content/w
!wget -q -nc https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-x4v3.pth -P /content/w
!wget -q -nc https://github.com/TencentARC/GFPGAN/releases/download/v1.3.0/GFPGANv1.4.pth -P /content/w
!wget -q -nc https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx -O /content/w/yunet.onnx
!ls -la /content/w
"""),
    ("code", """
# 2) upload your video, choose the 5 seconds and the look
from google.colab import files
import shutil, os
up = files.upload(); name = next(iter(up)); shutil.move(name, "/content/w/in.mp4"); print("uploaded", name)
START = 2.0           # seconds into the video
DURATION = 5.0        # seconds
BACKGROUND = "cohort" # "cohort" = black + crimson studio, or "upload" to use your own image (next cell)
RIM_COLOR_BGR = (60, 40, 255)   # crimson rim light on the right edge
FACE_RESTORE = 0.6    # 0 = off, 1 = full GFPGAN (0.5-0.7 keeps it natural)
"""),
    ("code", """
# (optional) your own background image: only if BACKGROUND = "upload"
if BACKGROUND == "upload":
    bgup = files.upload(); bname = next(iter(bgup)); shutil.move(bname, "/content/w/bg.jpg"); print("background", bname)
"""),
    ("code", """
# 3) process
import cv2, numpy as np, torch, subprocess
from spandrel import ModelLoader
dev = "cuda"
rvm = torch.hub.load("PeterL1n/RobustVideoMatting", "resnet50").eval().to(dev)
sr = ModelLoader().load_from_file("/content/w/realesr-general-x4v3.pth").to(dev).eval()
gfp = ModelLoader().load_from_file("/content/w/GFPGANv1.4.pth").to(dev).eval()
print("upscaler:", sr.architecture.name, "x", sr.scale, "| face:", gfp.architecture.name)

def upscale2(bgr8):
    # Real-ESRGAN x4 then down to x2 (cleaner than a plain x2 resize)
    t = torch.from_numpy(cv2.cvtColor(bgr8, cv2.COLOR_BGR2RGB)).to(dev).permute(2, 0, 1)[None].float() / 255
    with torch.no_grad():
        o = sr(t).clamp(0, 1)[0].permute(1, 2, 0).cpu().numpy()
    h, w = bgr8.shape[:2]
    return cv2.cvtColor(cv2.resize((o * 255).astype(np.uint8), (w * 2, h * 2), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2BGR)

# GFPGAN on the face only: align the 5 landmarks to the 512 FFHQ template, restore, warp back, soft-blend
FFHQ5 = np.array([[192.98, 239.95], [318.90, 240.19], [256.63, 314.02], [201.26, 371.41], [313.09, 371.15]], np.float32)
_m = np.zeros((512, 512), np.float32); cv2.rectangle(_m, (40, 40), (472, 472), 1, -1); FACE_MASK = cv2.GaussianBlur(_m, (0, 0), 22)
face_det = cv2.FaceDetectorYN.create("/content/w/yunet.onnx", "", (320, 320), 0.6, 0.3, 5000)
def restore_face(bgr8, amount):
    face_det.setInputSize((bgr8.shape[1], bgr8.shape[0]))
    _, faces = face_det.detect(bgr8)
    if faces is None or not len(faces): return bgr8
    lm = faces[np.argmax(faces[:, -1])][4:14].reshape(5, 2).astype(np.float32)
    M, _ = cv2.estimateAffinePartial2D(lm, FFHQ5, method=cv2.LMEDS)
    if M is None: return bgr8
    crop = cv2.warpAffine(bgr8, M, (512, 512), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    t = torch.from_numpy(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)).to(dev).permute(2, 0, 1)[None].float() / 255
    with torch.no_grad():
        # GFPGAN works in [-1, 1]; randomize_noise=False -> the same face gives the same result (no flicker)
        o = gfp.model(t * 2 - 1, return_rgb=False, randomize_noise=False)[0]
    o = (o + 1) / 2
    rest = cv2.cvtColor((o.clamp(0, 1)[0].permute(1, 2, 0).cpu().numpy() * 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
    inv = cv2.invertAffineTransform(M)
    h, w = bgr8.shape[:2]
    back = cv2.warpAffine(rest, inv, (w, h), flags=cv2.INTER_LINEAR).astype(np.float32)
    msk = cv2.warpAffine(FACE_MASK, inv, (w, h))[..., None] * amount
    return (bgr8.astype(np.float32) * (1 - msk) + back * msk).astype(np.uint8)
yunet = cv2.FaceDetectorYN.create("/content/w/yunet.onnx", "", (1080, 1920), 0.6, 0.3, 5000)

OW, OH = 1080, 1920
cap = cv2.VideoCapture("/content/w/in.mp4"); fps = cap.get(cv2.CAP_PROP_FPS) or 15
WARM = min(1.2, START); cap.set(cv2.CAP_PROP_POS_MSEC, (START - WARM) * 1000)
n_warm, n_out = int(round(WARM * fps)), int(round(DURATION * fps))

# backdrop, bigger than the frame so it can drift slowly (parallax)
rng = np.random.default_rng(7); BW, BH = int(OW * 1.25), int(OH * 1.1)
if BACKGROUND == "upload" and os.path.exists("/content/w/bg.jpg"):
    im = cv2.imread("/content/w/bg.jpg").astype(np.float32) / 255
    s = max(BW / im.shape[1], BH / im.shape[0]); im = cv2.resize(im, (int(im.shape[1] * s) + 1, int(im.shape[0] * s) + 1))
    y0, x0 = (im.shape[0] - BH) // 2, (im.shape[1] - BW) // 2
    bg = cv2.GaussianBlur(im[y0:y0 + BH, x0:x0 + BW], (0, 0), 6)            # shallow depth of field
else:
    yy, xx = np.ogrid[0:BH, 0:BW]; yy, xx = yy.astype(np.float32), xx.astype(np.float32)
    rad = lambda cx, cy, rx, ry: np.exp(-(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2))
    bg = np.full((BH, BW, 3), 6 / 255, np.float32)
    bg += rad(BW * .5, BH * .36, BW * .42, BH * .30)[..., None] * np.array([46, 16, 200], np.float32) / 255 * .55
    bg += rad(BW * .82, BH * .18, BW * .25, BH * .18)[..., None] * np.array([30, 40, 120], np.float32) / 255 * .35
    bok = np.zeros((BH, BW, 3), np.float32)
    for _ in range(38):
        col = (np.array([40, 30, 210] if rng.random() < .6 else [120, 170, 235], np.float32) / 255 * rng.uniform(.25, .7)).tolist()
        cv2.circle(bok, (int(rng.uniform(0, BW)), int(rng.uniform(0, BH * .75))), int(rng.uniform(18, 70)), col, -1, cv2.LINE_AA)
    bg = cv2.GaussianBlur(np.clip(bg + cv2.GaussianBlur(bok, (0, 0), 9) * .55, 0, 1), (0, 0), 2)
def backdrop(k):
    dx = int((BW - OW) * (0.5 + 0.35 * np.sin(k / (fps * 6.0)))); dy = (BH - OH) // 2
    return bg[dy:dy + OH, dx:dx + OW]
vy, vx = np.ogrid[0:OH, 0:OW]
vig = (1 - .55 * np.clip(((vx - OW / 2) / (OW * .62)) ** 2 + ((vy - OH * .45) / (OH * .62)) ** 2, 0, 1)).astype(np.float32)[..., None]
GRAIN = [rng.standard_normal((OH, OW, 1), dtype=np.float32) * .01 for _ in range(3)]
side = np.linspace(0, 1, OW, dtype=np.float32)[None, :, None]
rimc = side * np.array(RIM_COLOR_BGR, np.float32) / 255 * .9 + (1 - side) * np.array([235, 230, 225], np.float32) / 255 * .35
gy, gx = np.ogrid[0:OH, 0:OW]

enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OW}x{OH}", "-r", f"{fps:.4f}", "-i", "-",
    "-ss", f"{START:.3f}", "-t", f"{DURATION:.3f}", "-i", "/content/w/in.mp4", "-map", "0:v", "-map", "1:a?",
    "-af", "highpass=f=90,afftdn=nf=-25,loudnorm=I=-15:TP=-1.5:LRA=9", "-vf", "fps=30",
    "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest",
    "/content/studio_clip.mp4"], stdin=subprocess.PIPE)
rec = [None] * 4; cx_s = None; mid = None; face_s = None
with torch.no_grad():
    for i in range(n_warm + n_out):
        ok, frame = cap.read()
        if not ok: break
        t = torch.from_numpy(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).to(dev).permute(2, 0, 1)[None].float() / 255
        fgr, pha, *rec = rvm(t, *rec, downsample_ratio=0.4)
        if i < n_warm: continue
        k = i - n_warm
        a = pha[0, 0].cpu().numpy(); fg = cv2.cvtColor(fgr[0].permute(1, 2, 0).cpu().numpy(), cv2.COLOR_RGB2BGR)
        # 9:16 crop that follows the person (smoothed)
        cols = a.sum(0); cx = float((cols * np.arange(a.shape[1])).sum() / max(cols.sum(), 1e-6))
        cx_s = cx if cx_s is None else cx_s * .85 + cx * .15
        cw = int(a.shape[0] * 9 / 16); x0 = int(np.clip(cx_s - cw / 2, 0, a.shape[1] - cw))
        fgc, ac, frc = fg[:, x0:x0 + cw], a[:, x0:x0 + cw], frame[:, x0:x0 + cw]
        # sharpen (Real-ESRGAN x2), restore the face (GFPGAN, blended), then to 1080x1920
        up = upscale2((np.clip(fgc, 0, 1) * 255).astype(np.uint8))
        if FACE_RESTORE > 0: up = restore_face(up, FACE_RESTORE)
        lab = cv2.cvtColor(cv2.resize(up, (OW, OH), interpolation=cv2.INTER_LANCZOS4), cv2.COLOR_BGR2LAB)
        lab[..., 0] = cv2.createCLAHE(clipLimit=1.6, tileGridSize=(8, 8)).apply(lab[..., 0])
        fgU = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR).astype(np.float32) / 255
        aU = cv2.GaussianBlur(cv2.resize(ac, (OW, OH), interpolation=cv2.INTER_LINEAR), (0, 0), .8)
        # soft key light on the face (front-left)
        _, faces = yunet.detect((np.clip(fgU, 0, 1) * 255).astype(np.uint8))
        if faces is not None and len(faces):
            f = faces[np.argmax(faces[:, -1])][:4]; face_s = f if face_s is None else face_s * .7 + f * .3
        if face_s is not None:
            fx, fy, fw, fh = face_s
            key = np.exp(-(((gx - (fx + fw * .45)) / (fw * 1.6)) ** 2 + ((gy - (fy + fh * .45)) / (fh * 1.8)) ** 2)).astype(np.float32)
            fgU = fgU * (1 + .22 * key[..., None])
        m = aU > .5                                                   # white balance on the person
        if m.sum() > 500:
            means = fgU[m].mean(0); fgU = fgU * (means.mean() / np.maximum(means, 1e-3)) ** .6
        # rim light + light wrap, composite, grade
        inner = cv2.erode(aU, np.ones((9, 9), np.uint8))
        edge = cv2.GaussianBlur(np.clip(aU - inner, 0, 1), (0, 0), 6)[..., None]
        B = backdrop(k)
        fgU = np.clip(fgU + edge * rimc + cv2.GaussianBlur(B, (0, 0), 18) * edge * .6, 0, 1)
        o = fgU * aU[..., None] + B * (1 - aU[..., None])
        o = np.clip(o + .12 * np.sin(2 * np.pi * (o - .5)) * o * (1 - o) * 2.2, 0, 1)
        o = o * vig + GRAIN[k % 3]
        o8 = (np.clip(o, 0, 1) * 255).astype(np.uint8)
        enc.stdin.write(o8.tobytes())
        if k == n_out // 2: mid = (cv2.resize(frc, (OW, OH), interpolation=cv2.INTER_LANCZOS4), o8)
        print(f"\\rframe {k + 1}/{n_out}", end="")
enc.stdin.close(); enc.wait()
cv2.imwrite("/content/before_after.jpg", np.hstack(mid))
print("\\ndone")
"""),
    ("code", """
# 4) look + download
from IPython.display import Image, display, HTML
from base64 import b64encode
display(Image("/content/before_after.jpg", width=900))
display(HTML(f'<video width=360 controls src="data:video/mp4;base64,{b64encode(open("/content/studio_clip.mp4","rb").read()).decode()}"></video>'))
files.download("/content/studio_clip.mp4"); files.download("/content/before_after.jpg")
"""),
]
