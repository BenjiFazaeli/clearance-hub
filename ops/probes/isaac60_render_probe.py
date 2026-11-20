"""Go/no-go render probe for RoboLab on Isaac Sim 6.0.1 (or 5.0; the script is stack-neutral).

Builds the DROID joint-position environment for one task, resets twice like RoboLab's
episode loop, steps a few hold actions, and saves every camera frame of env 0 as PNG with
its mean and standard deviation. Prints the stack versions, the GPU, the effective
/rtx/post/aa/op and the DLSS execMode, so the run can be compared with the 5.0 runs.

    python isaac60_render_probe.py --task BananaInBowlTask --out DIR --headless
"""
import argparse
import json
import os
import sys
import traceback


def main() -> int:
    import cv2  # RoboLab requires cv2 before isaaclab
    from isaaclab.app import AppLauncher

    parser = argparse.ArgumentParser()
    parser.add_argument("--task", default="BananaInBowlTask")
    parser.add_argument("--num-envs", type=int, default=2)
    parser.add_argument("--steps", type=int, default=30)
    parser.add_argument("--policy", default="pi05", help="RoboLab camera preset owner (pi05: two cameras)")
    parser.add_argument("--out", required=True)
    AppLauncher.add_app_launcher_args(parser)
    args, _ = parser.parse_known_args()
    args.enable_cameras = True
    os.makedirs(args.out, exist_ok=True)
    app = AppLauncher(args).app
    report = {"task": args.task, "num_envs": args.num_envs, "steps": args.steps}
    try:
        from importlib.metadata import version

        import carb
        import torch
        from robolab.core.environments.runtime import create_env
        from robolab.core.utils.isaaclab_compat import as_torch
        from robolab.registrations.droid.auto_env_registrations_jointpos import (
            auto_register_droid_envs,
        )

        for pkg in ("isaacsim", "isaaclab", "torch", "numpy", "warp-lang"):
            try:
                report[pkg] = version(pkg)
            except Exception:  # noqa: BLE001
                report[pkg] = None
        report["gpu"] = torch.cuda.get_device_name(0)
        auto_register_droid_envs(task=[args.task])
        env, _ = create_env(args.task, device=args.device, seed=0, num_envs=args.num_envs, policy=args.policy)
        obs, _ = env.reset()
        obs, _ = env.reset()
        dim = env.action_manager.total_action_dim
        joint = as_torch(env.scene["robot"].data.joint_pos)[:, :dim].clone()
        for _ in range(args.steps):
            obs, *_ = env.step(joint)
        settings = carb.settings.get_settings()
        report["aa_op"] = settings.get("/rtx/post/aa/op")
        report["dlss_execMode"] = settings.get("/rtx/post/dlss/execMode")
        report["rendermode"] = settings.get("/rtx/rendermode")
        frames = {}
        for name, value in obs["image_obs"].items():
            img = as_torch(value)[0].detach().cpu().numpy()
            frames[name] = {"shape": list(img.shape), "mean": float(img.mean()), "std": float(img.std())}
            cv2.imwrite(os.path.join(args.out, name + ".png"), cv2.cvtColor(img.astype("uint8"), cv2.COLOR_RGB2BGR))
        report["frames"] = frames
        report["render_ok"] = bool(frames) and all(f["std"] > 5.0 for f in frames.values())
        env.close()
    except Exception as error:  # noqa: BLE001
        traceback.print_exc()
        report["error"] = repr(error)
        report["render_ok"] = False
    print("[probe] " + json.dumps(report, sort_keys=True), flush=True)
    with open(os.path.join(args.out, "report.json"), "w") as f:
        json.dump(report, f, indent=1, sort_keys=True)
    app.close()
    return 0 if report["render_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
