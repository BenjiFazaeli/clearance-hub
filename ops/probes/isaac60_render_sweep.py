"""One render variant of RoboLab on Isaac Sim 6: frames, noise and step time.

Like isaac60_render_probe.py, plus render options:
  --renderer realtime|pathtracing      RoboLab's renderer choice
  --rendering_mode performance|balanced|quality   (Isaac Lab AppLauncher's own option)
  --carb KEY=VALUE ...                 RenderCfg.carb_settings, applied before the sim starts
  --post-carb KEY=VALUE ...            carb settings set after the env exists (e.g. /rtx/rendermode)
Noise = mean |grey - grey(median3x3)|; the Isaac 5 default frames of this task read 1.0 / 1.4.
"""
import argparse
import json
import os
import sys
import time
import traceback


def _value(text):
    try:
        return json.loads(text)
    except ValueError:
        return text


def _noise(img):
    import cv2
    import numpy as np

    img = np.ascontiguousarray(img).astype("uint8")
    g = img.astype("float32").mean(-1)
    return float(abs(g - cv2.medianBlur(img, 3).astype("float32").mean(-1)).mean())


def main() -> int:
    import cv2
    from isaaclab.app import AppLauncher

    parser = argparse.ArgumentParser()
    parser.add_argument("--task", default="BananaInBowlTask")
    parser.add_argument("--num-envs", type=int, default=2)
    parser.add_argument("--steps", type=int, default=30)
    parser.add_argument("--renderer", default="realtime")
    parser.add_argument("--carb", nargs="*", default=[])
    parser.add_argument("--post-carb", nargs="*", default=[])
    parser.add_argument("--out", required=True)
    AppLauncher.add_app_launcher_args(parser)
    args, _ = parser.parse_known_args()
    args.enable_cameras = True
    os.makedirs(args.out, exist_ok=True)
    app = AppLauncher(args).app
    report = {k: getattr(args, k, None) for k in ("task", "num_envs", "steps", "renderer", "rendering_mode", "carb", "post_carb")}
    try:
        import carb
        import torch
        from clearance_sim.adapters.robolab import state_logger
        from robolab.core.environments.runtime import create_env
        from robolab.core.utils.isaaclab_compat import as_torch
        from robolab.registrations.droid.auto_env_registrations_jointpos import (
            auto_register_droid_envs,
        )

        pre = {k: _value(v) for k, v in (item.split("=", 1) for item in args.carb)}
        auto_register_droid_envs(task=[args.task])
        if pre:
            def set_carb(env_cfg):
                merged = dict(env_cfg.sim.render.carb_settings or {})
                merged.update(pre)
                env_cfg.sim.render.carb_settings = merged
            state_logger.wrap_registered_envs(set_carb, "_probe_carb")
        report["gpu"] = torch.cuda.get_device_name(0)
        env, _ = create_env(args.task, device=args.device, seed=0, num_envs=args.num_envs, policy="pi05",
                            renderer=args.renderer, rendering_mode=getattr(args, "rendering_mode", None))
        settings = carb.settings.get_settings()
        for item in args.post_carb:
            key, value = item.split("=", 1)
            settings.set(key, _value(value))
        obs, _ = env.reset()
        obs, _ = env.reset()
        dim = env.action_manager.total_action_dim
        joint = as_torch(env.scene["robot"].data.joint_pos)[:, :dim].clone()
        t0 = time.time()
        for _ in range(args.steps):
            obs, *_ = env.step(joint)
        report["s_per_step"] = round((time.time() - t0) / max(args.steps, 1), 4)
        for key in ("/rtx/rendermode", "/rtx/post/aa/op", "/rtx-transient/dldenoiser/enabled",
                    "/rtx/post/dlss/execMode", "/rtx/pathtracing/optixDenoiser/enabled", "/rtx/pathtracing/spp"):
            report[key] = settings.get(key)
        frames = {}
        for name, value in obs["image_obs"].items():
            img = as_torch(value)[0].detach().cpu().numpy()
            frames[name] = {"mean": round(float(img.mean()), 2), "noise": round(_noise(img), 2)}
            cv2.imwrite(os.path.join(args.out, name + ".png"), cv2.cvtColor(img.astype("uint8"), cv2.COLOR_RGB2BGR))
        report["frames"] = frames
        report["render_ok"] = bool(frames)
        env.close()
    except Exception as error:  # noqa: BLE001
        traceback.print_exc()
        report["error"] = repr(error)
        report["render_ok"] = False
    print("[sweep] " + json.dumps(report, sort_keys=True), flush=True)
    with open(os.path.join(args.out, "report.json"), "w") as f:
        json.dump(report, f, indent=1, sort_keys=True)
    app.close()
    return 0 if report["render_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
