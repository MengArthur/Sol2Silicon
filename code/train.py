"""Train a YOLO-OBB module detector for one modality. Re-running the same command resumes.

  python train.py --mod EO      # yolo11m-obb, 1280 px, batch 4
  python train.py --mod IR      # yolo11m-obb, 1024 px, batch 8
  python train.py --mod EO --full          # train on all groups (for the final submission)
  python train.py --mod IR --full --tag pal --data data_IR_fullpal.yaml --epochs 60 --patience 0   # + colour copies
  With --full the validation images are inside training: use weights/last.pt, not best.pt.
"""
import argparse
import os

os.environ["MPLBACKEND"] = "Agg"          # headless server: never try to open a Tk window for plots
import matplotlib                          # noqa: E402

matplotlib.use("Agg", force=True)

from common import RUNS, YOLO              # noqa: E402


def finished(last):
    """A run whose last.pt has no optimizer/epoch left (stripped at the end of training) is complete."""
    import torch
    ck = torch.load(last, map_location="cpu", weights_only=False)
    return ck.get("epoch", -1) == -1 or ck.get("optimizer") is None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod", choices=["EO", "IR"], required=True)
    ap.add_argument("--model", default="yolo11m-obb.pt")
    ap.add_argument("--imgsz", type=int, default=None)
    ap.add_argument("--batch", type=int, default=None)
    ap.add_argument("--epochs", type=int, default=100)
    ap.add_argument("--full", action="store_true", help="train on train+val groups")
    ap.add_argument("--tag", default="v2")
    ap.add_argument("--patience", type=int, default=30, help="0 = no early stopping (use with --full: val is inside training)")
    ap.add_argument("--data", default=None, help="dataset yaml name in ~/solar/yolo (overrides --full's choice)")
    args = ap.parse_args()

    from ultralytics import YOLO as UYOLO

    imgsz = args.imgsz or (1280 if args.mod == "EO" else 1024)
    batch = args.batch or (4 if args.mod == "EO" else 8)
    name = f"{args.mod}_{args.tag}" + ("_full" if args.full else "")
    run = RUNS / name
    done = run / "DONE"
    last = run / "weights" / "last.pt"
    best = run / "weights" / "best.pt"
    if done.exists():
        print(f"{name} already finished -> {run / 'weights'}")
        return

    if last.exists() and best.exists() and finished(last):
        # training completed earlier but the script died afterwards (e.g. while plotting)
        print(f"{name}: training had already completed -> {best}")
    elif last.exists():
        print(f"resuming {name} from {last}")
        UYOLO(str(last)).train(resume=True)
    else:
        data = YOLO / (args.data or (f"data_{args.mod}_full.yaml" if args.full else f"data_{args.mod}.yaml"))
        UYOLO(args.model).train(
            data=str(data), imgsz=imgsz, batch=batch, epochs=args.epochs,
            project=str(RUNS), name=name, exist_ok=True,
            patience=args.patience or 10_000, cos_lr=True, close_mosaic=10, workers=8, seed=0,
            fliplr=0.5, flipud=0.5, degrees=10, scale=0.6, hsv_v=0.5, amp=True, plots=True,
        )
    done.write_text("ok\n")
    print("finished", name)


if __name__ == "__main__":
    main()
