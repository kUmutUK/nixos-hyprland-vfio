#!/usr/bin/env python3
"""Unit tests for the MangoHud CSV summarizer."""
from pathlib import Path
import importlib.util
import os
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("benchmark-report.py")
SPEC = importlib.util.spec_from_file_location("benchmark_report", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class BenchmarkReportTests(unittest.TestCase):
    def test_summary_calculates_average_low_fps_and_p99(self) -> None:
        fps = [100.0] * 98 + [50.0] * 2
        frametime = [10.0] * 98 + [30.0] * 2
        report = MODULE.summarize(fps, frametime)
        self.assertEqual(report["samples"], 100)
        self.assertAlmostEqual(report["average_fps"], 99.0)
        self.assertAlmostEqual(report["one_percent_low_fps"], 50.0)
        self.assertAlmostEqual(report["frametime_p99_ms"], 30.0)

    def test_reader_skips_mangohud_metadata_header(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "sample.csv"
            csv_path.write_text(
                "MangoHud version,0.7.x\nOS,Linux\nfps,frametime,gpu_load\n100,10,90\n50,30,95\n",
                encoding="utf-8",
            )
            fps, frametime = MODULE.read_samples(csv_path)
            self.assertEqual(fps, [100.0, 50.0])
            self.assertEqual(frametime, [10.0, 30.0])

    def test_missing_header_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "sample.csv"
            csv_path.write_text("no fps here\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                MODULE.read_samples(csv_path)


    def test_capture_script_reads_arguments_and_writes_full_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            csv_path = root / "mangohud.csv"
            csv_path.write_text(
                "MangoHud version,0.7.x\nOS,Linux\nfps,frametime,gpu_load\n100,10,90\n50,30,95\n",
                encoding="utf-8",
            )
            output_root = root / "benchmarks"
            env = os.environ.copy()
            env["BENCHMARK_ROOT"] = str(output_root)
            result = subprocess.run(
                [
                    "bash",
                    str(Path(__file__).with_name("benchmark-capture.sh")),
                    "smoke-test",
                    str(csv_path),
                ],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )
            folders = list(output_root.iterdir())
            self.assertEqual(len(folders), 1)
            report = (folders[0] / "summary.txt").read_text(encoding="utf-8")
            metadata = (folders[0] / "system.txt").read_text(encoding="utf-8")
            self.assertIn("Benchmark captured:", result.stdout)
            self.assertIn("Average FPS:", report)
            self.assertIn("1% low FPS:", report)
            self.assertIn("Frametime p99:", report)
            self.assertIn("label=smoke-test", metadata)
            self.assertEqual(
                (folders[0] / "mangohud.csv").read_text(encoding="utf-8"),
                csv_path.read_text(encoding="utf-8"),
            )


    def test_capture_uses_distinct_directories_for_same_timestamp_and_label(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output_root = root / "benchmarks"
            bin_dir = root / "bin"
            bin_dir.mkdir()
            date_stub = bin_dir / "date"
            date_stub.write_text(
                "#!/bin/sh\n"
                'case "${1:-}" in\n'
                '  +%Y%m%d-%H%M%S) printf "%s\\n" "20261210-123456" ;;\n'
                '  --iso-8601=seconds) printf "%s\\n" "2026-12-10T12:34:56+00:00" ;;\n'
                "  *) exit 99 ;;\n"
                "esac\n",
                encoding="utf-8",
            )
            os.chmod(date_stub, 0o755)

            env = os.environ.copy()
            env["BENCHMARK_ROOT"] = str(output_root)
            env["PATH"] = str(bin_dir) + os.pathsep + env["PATH"]
            capture = Path(__file__).with_name("benchmark-capture.sh")

            first = subprocess.run(
                ["bash", str(capture), "same-second"],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )
            second = subprocess.run(
                ["bash", str(capture), "same-second"],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )

            folders = sorted(path for path in output_root.iterdir() if path.is_dir())
            self.assertEqual(len(folders), 2)
            self.assertNotEqual(folders[0], folders[1])
            self.assertTrue(all((folder / "system.txt").is_file() for folder in folders))
            self.assertTrue(all(folder.name.startswith("20261210-123456-same-second.") for folder in folders))
            self.assertIn("Benchmark captured:", first.stdout)
            self.assertIn("Benchmark captured:", second.stdout)


if __name__ == "__main__":
    unittest.main()
