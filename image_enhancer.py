"""Telegram image enhancement using Real-ESRGAN + GFPGAN.

Models are downloaded lazily on the first image request and cached on disk.
"""
from __future__ import annotations

import logging
import os
import urllib.request
from pathlib import Path
from threading import Lock

import cv2
import torch
from basicsr.archs.rrdbnet_arch import RRDBNet
from gfpgan import GFPGANer
from realesrgan import RealESRGANer

logger = logging.getLogger(__name__)

MODEL_DIR = Path(os.getenv("IMAGE_MODEL_DIR", "weights"))
REALESRGAN_PATH = MODEL_DIR / "RealESRGAN_x4plus.pth"
GFPGAN_PATH = MODEL_DIR / "GFPGANv1.4.pth"

REALESRGAN_URL = (
    "https://github.com/xinntao/Real-ESRGAN/releases/download/"
    "v0.1.0/RealESRGAN_x4plus.pth"
)
GFPGAN_URL = (
    "https://github.com/TencentARC/GFPGAN/releases/download/"
    "v1.3.0/GFPGANv1.4.pth"
)

_MAX_IMAGE_PIXELS = int(os.getenv("IMAGE_MAX_PIXELS", "25000000"))
_model_lock = Lock()
_enhancer = None


def _download_model(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_file() and destination.stat().st_size > 1024 * 1024:
        return

    temporary = destination.with_suffix(destination.suffix + ".part")
    logger.info("Downloading image model: %s", destination.name)
    request = urllib.request.Request(
        url, headers={"User-Agent": "MOSTAFA-AI-image-enhancer"}
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            with temporary.open("wb") as output:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)
        if temporary.stat().st_size <= 1024 * 1024:
            raise RuntimeError(f"Downloaded model is unexpectedly small: {destination.name}")
        temporary.replace(destination)
    finally:
        if temporary.exists():
            temporary.unlink()


def _get_enhancer() -> GFPGANer:
    global _enhancer
    if _enhancer is not None:
        return _enhancer

    with _model_lock:
        if _enhancer is not None:
            return _enhancer

        _download_model(REALESRGAN_URL, REALESRGAN_PATH)
        _download_model(GFPGAN_URL, GFPGAN_PATH)

        use_cuda = torch.cuda.is_available()
        device = torch.device("cuda" if use_cuda else "cpu")
        background_model = RRDBNet(
            num_in_ch=3,
            num_out_ch=3,
            num_feat=64,
            num_block=23,
            num_grow_ch=32,
            scale=4,
        )
        background_upsampler = RealESRGANer(
            scale=4,
            model_path=str(REALESRGAN_PATH),
            model=background_model,
            tile=int(os.getenv("IMAGE_TILE_SIZE", "0")),
            tile_pad=10,
            pre_pad=0,
            half=use_cuda,
            device=device,
        )
        _enhancer = GFPGANer(
            model_path=str(GFPGAN_PATH),
            upscale=4,
            arch="clean",
            channel_multiplier=2,
            bg_upsampler=background_upsampler,
            device=device,
        )
        logger.info("Image enhancer loaded on %s", device)
        return _enhancer


def enhance_image(input_path: str, output_path: str) -> str:
    """Enhance an image and restore detected faces while upscaling the background."""
    image = cv2.imread(input_path, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("تعذر قراءة الصورة. جرّب إرسالها كصورة أو ملف JPG/PNG.")

    height, width = image.shape[:2]
    if height * width > _MAX_IMAGE_PIXELS:
        raise ValueError(
            f"الصورة كبيرة جداً. الحد الحالي {_MAX_IMAGE_PIXELS:,} بكسل."
        )

    enhancer = _get_enhancer()
    _, _, restored_image = enhancer.enhance(
        image,
        has_aligned=False,
        only_center_face=False,
        paste_back=True,
    )
    if restored_image is None:
        raise RuntimeError("لم يتمكن محسن الصور من إنتاج صورة نهائية.")

    if not cv2.imwrite(output_path, restored_image):
        raise RuntimeError("تعذر حفظ الصورة المحسنة.")
    return output_path
