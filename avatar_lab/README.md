# Avatar lab — quality R&D (photo → 3D avatar, 10–20 s video → avatar)

Notebooks run on **Colab free (T4)**. They never contain anyone's photo or video: the user uploads them
inside Colab at run time. Baselines here are for **research comparison only** (FLAME / InsightFace are
non-commercial); our own method is built on commercial-safe models (FLAME 2023 Open / Google GNM Head, gsplat).

| Notebook | What it measures |
|---|---|
| [01_photo_baseline_gagavatar.ipynb](colab/01_photo_baseline_gagavatar.ipynb) — [open in Colab](https://colab.research.google.com/github/hassankhan2510/ytautomation/blob/main/avatar_lab/colab/01_photo_baseline_gagavatar.ipynb) | one photo → GAGAvatar (NeurIPS'24): talking re-enactment + head-turn sweep −90°…+90° (where 3D consistency breaks) |
| [02_video_studio_shot.ipynb](colab/02_video_studio_shot.ipynb) — [open in Colab](https://colab.research.google.com/github/hassankhan2510/ytautomation/blob/main/avatar_lab/colab/02_video_studio_shot.ipynb) | webcam clip → 9:16 studio shot: video matting, Real-ESRGAN, GFPGAN (blended), key + rim light, light wrap, branded or uploaded backdrop, cleaned audio |

Regenerate notebooks: `python avatar_lab/colab/make_notebooks.py`
