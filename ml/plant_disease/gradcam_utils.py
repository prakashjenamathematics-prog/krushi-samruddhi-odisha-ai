import base64
import io
import numpy as np
from PIL import Image
import torch
import torch.nn.functional as F


def generate_gradcam_overlay_base64(
    model: torch.nn.Module,
    input_tensor: torch.Tensor,
    original_pil: Image.Image,
    target_class_idx: int,
    target_layer: torch.nn.Module,
) -> str | None:
    """
    Compute authentic Grad-CAM (Selvaraju et al., ICCV 2017) on `target_layer`
    for `target_class_idx` and return a data:image/png;base64 overlay string.
    """
    activations = []
    gradients = []

    def fwd_hook(_module, _inp, out):
        activations.append(out.detach())

    def bwd_hook(_module, _grad_in, grad_out):
        gradients.append(grad_out[0].detach())

    h_fwd = target_layer.register_forward_hook(fwd_hook)
    h_bwd = target_layer.register_full_backward_hook(bwd_hook)

    try:
        model.zero_grad(set_to_none=True)
        x = input_tensor.clone().detach().requires_grad_(True)
        logits = model(x)
        score = logits[0, int(target_class_idx)]
        score.backward()

        if not activations or not gradients:
            return None

        act = activations[0][0]   # [C, H, W]
        grad = gradients[0][0]    # [C, H, W]

        weights = grad.mean(dim=(1, 2), keepdim=True)  # [C, 1, 1]
        cam = F.relu((weights * act).sum(dim=0))       # [H, W]

        cam_min, cam_max = float(cam.min()), float(cam.max())
        if cam_max - cam_min < 1e-7:
            return None
        cam_norm = ((cam - cam_min) / (cam_max - cam_min)).cpu().numpy()

        # Resize heatmap smoothly to 224x224
        cam_img = Image.fromarray(np.uint8(cam_norm * 255.0)).resize((224, 224), resample=Image.BILINEAR)
        heat = np.asarray(cam_img, dtype=np.float32) / 255.0

        # Apply clean jet-like colormap without requiring matplotlib
        r = np.clip(1.5 - np.abs(4.0 * heat - 3.0), 0.0, 1.0)
        g = np.clip(1.5 - np.abs(4.0 * heat - 2.0), 0.0, 1.0)
        b = np.clip(1.5 - np.abs(4.0 * heat - 1.0), 0.0, 1.0)
        cmap_rgb = np.stack([r, g, b], axis=-1) * 255.0

        base_rgb = np.asarray(original_pil.convert("RGB").resize((224, 224), Image.BILINEAR), dtype=np.float32)
        alpha = (0.45 * heat[..., None]) + 0.12
        blended = np.clip((1.0 - alpha) * base_rgb + alpha * cmap_rgb, 0, 255).astype(np.uint8)

        out_pil = Image.fromarray(blended)
        buf = io.BytesIO()
        out_pil.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/png;base64,{b64}"
    finally:
        h_fwd.remove()
        h_bwd.remove()
