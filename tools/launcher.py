"""Windows bundle entry point."""
import multiprocessing
import sys


def smoke_test():
    import json
    from pathlib import Path
    from tempfile import TemporaryDirectory

    from PySide6.QtWidgets import QApplication
    from transferfilm.export import export
    from transferfilm.model import predict, train
    from transferfilm.window import Window

    app = QApplication([])
    w = Window()
    w.show()
    w.open_demo()
    w.field_toggle.click()
    w.refresh()
    app.processEvents()
    with TemporaryDirectory() as temp:
        root = Path(temp)
        doc = w.doc
        doc.layers[0, 195:205, 300:310] = 4
        w.edited()
        w.copy_btn.click()
        assert doc.layers[2].sum() == 100 and "Bearing" in w.summary.text()
        folder = export(root, doc, w.mask, 0.55, cutoff=w.cut.value())
        assert (folder / "overlay.png").is_file()
        assert (folder / "areas.csv").is_file() and w.mask[0, 0] == 6
        doc.layers[0, 115:125, 130:140] = 2
        doc.layers[0, 215:225, 235:245] = 1
        w.model = train(doc)
        w.raw = predict(w.model, doc)
        w.method.setCurrentIndex(1)
        folder = export(root, doc, w.mask, 0.55, model=w.model, threshold=0.6)
        assert json.loads((folder / "parameters.json").read_text("utf8"))["synthetic"]
        assert (folder / "mask.png").stat().st_size > 0
        doc.load(folder / "annotations.npz")
        assert doc.field_pct == 90
    w.close()


if __name__ == "__main__":
    multiprocessing.freeze_support()
    if sys.argv[1:] == ["--self-test"]:
        import traceback
        try:
            smoke_test()
        except Exception:
            # The builder runs this flag from a fresh temporary directory.
            with open("self-test-error.txt", "x", encoding="utf8") as report:
                traceback.print_exc(file=report)
            sys.exit(1)
    else:
        from transferfilm.__main__ import main
        main()
