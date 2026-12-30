import importlib.util
import pathlib
import tempfile
import unittest


MODULE_PATH = pathlib.Path(__file__).with_name("drc_check.py")
spec = importlib.util.spec_from_file_location("drc_check", MODULE_PATH)
drc_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drc_check)


class NetClass:
    def __init__(self, name, clearance=0.2, track_width=0.1, via_diameter=0.4, via_drill=0.2):
        self.name = name
        self.clearance = clearance
        self.track_width = track_width
        self.via_diameter = via_diameter
        self.via_drill = via_drill

    def GetName(self):
        return self.name

    def GetClearance(self):
        return self.clearance

    def GetTrackWidth(self):
        return self.track_width

    def GetViaDiameter(self):
        return self.via_diameter

    def GetViaDrill(self):
        return self.via_drill

    def SetClearance(self, value):
        self.clearance = value


class FakeTrack:
    def __init__(self, netname, width, via=False, drill=0):
        self.netname = netname
        self.width = width
        self.via = via
        self.drill = drill

    def GetNetname(self):
        return self.netname

    def Type(self):
        return 1 if self.via else 0

    def GetWidth(self):
        return self.width

    def GetDrill(self):
        return self.drill


class FakeBoard:
    def __init__(self, unconnected=0):
        self.classes = {
            "Default": NetClass("Default", clearance=0.2),
            "USB": NetClass("USB", clearance=0.1),
        }
        self.settings = type(
            "Settings",
            (),
            {
                "m_HoleClearance": 0.2,
                "m_ViasMinSize": 0.45,
                "m_MinThroughDrill": 0.3,
                "m_NetSettings": type("NetSettings", (), {"m_DefaultNetClass": self.classes["Default"]})(),
            },
        )()
        self.tracks = [
            FakeTrack("USB_DP_MCU", 0.11),
            FakeTrack("USB_CC1", 0.12),
            FakeTrack("USB_DP_CONN", 0.45, via=True, drill=0.22),
            FakeTrack("GND", 0.01),
        ]
        self.unconnected = unconnected

    def GetDesignSettings(self):
        return self.settings

    def GetAllNetClasses(self):
        return self.classes

    def GetTracks(self):
        return self.tracks

    def BuildConnectivity(self):
        pass

    def GetConnectivity(self):
        unconnected = self.unconnected
        return type(
            "Connectivity",
            (),
            {"GetUnconnectedCount": lambda self, _include: unconnected},
        )()


class FakePcbnew:
    EDA_UNITS_MILLIMETRES = 0
    PCB_VIA_T = 1
    ToMM = staticmethod(lambda value: value)
    FromMM = staticmethod(lambda value: value)

    def __init__(self, board, report_writer):
        self.board = board
        self.report_writer = report_writer

    def LoadBoard(self, _path):
        return self.board

    def WriteDRCReport(self, board, path, units, keep):
        return self.report_writer(board, path, units, keep)


class DRCCheckTests(unittest.TestCase):
    def test_failed_report_write_discards_old_report_and_raises(self):
        with tempfile.TemporaryDirectory() as directory:
            report_path = pathlib.Path(directory) / "drc.rpt"
            report_path.write_text("old clean report")

            with self.assertRaises(drc_check.DRCReportError):
                drc_check.write_report(None, report_path, 0, lambda *_args: False)

            self.assertFalse(report_path.exists())

    def test_successful_report_write_returns_fresh_report_contents(self):
        with tempfile.TemporaryDirectory() as directory:
            report_path = pathlib.Path(directory) / "drc.rpt"
            report_path.write_text("old clean report")

            def writer(_board, path, _units, _keep):
                pathlib.Path(path).write_text("fresh DRC report")
                return True

            report = drc_check.write_report(None, report_path, 0, writer)

            self.assertEqual(report, "fresh DRC report")

    def test_sweep_without_clearance_violations_does_not_invent_minimum(self):
        self.assertIsNone(drc_check.parse_sweep_minimum("no clearance blocks", "hole_clearance"))

    def test_usb_dimensions_are_measured_from_usb_tracks_and_vias(self):
        dimensions = drc_check.usb_dimensions(
            FakeBoard(),
            type("Pcbnew", (), {"PCB_VIA_T": 1, "ToMM": staticmethod(lambda value: value)})(),
        )

        self.assertEqual(dimensions, {"track_width": 0.11, "via_diameter": 0.45, "via_drill": 0.22})

    def test_notes_are_not_updated_when_normal_drc_fails(self):
        board = FakeBoard()
        pcbnew = FakePcbnew(board, lambda _board, path, _units, _keep: (pathlib.Path(path).write_text("Severity: error") or True))
        with tempfile.TemporaryDirectory() as directory:
            pcb_dir = pathlib.Path(directory) / "pcb"
            pcb_dir.mkdir()
            docs = pathlib.Path(directory) / "docs"
            docs.mkdir()
            netlist = docs / "netlist.md"
            netlist.write_text("existing notes\n")
            previous_here = drc_check.HERE
            drc_check.HERE = str(pcb_dir)
            try:
                with self.assertRaises(drc_check.DRCReportError):
                    drc_check.run("board.kicad_pcb", str(pathlib.Path(directory) / "drc.rpt"), True, pcbnew)
            finally:
                drc_check.HERE = previous_here

            self.assertEqual(netlist.read_text(), "existing notes\n")

    def test_notes_are_not_updated_when_connectivity_fails(self):
        board = FakeBoard(unconnected=1)
        pcbnew = FakePcbnew(
            board,
            lambda _board, path, _units, _keep: (pathlib.Path(path).write_text("DRC clean") or True),
        )
        with tempfile.TemporaryDirectory() as directory:
            pcb_dir = pathlib.Path(directory) / "pcb"
            pcb_dir.mkdir()
            docs = pathlib.Path(directory) / "docs"
            docs.mkdir()
            netlist = docs / "netlist.md"
            netlist.write_text("existing notes\n")
            previous_here = drc_check.HERE
            drc_check.HERE = str(pcb_dir)
            try:
                with self.assertRaises(drc_check.DRCReportError):
                    drc_check.run("board.kicad_pcb", str(pcb_dir / "drc.rpt"), True, pcbnew)
            finally:
                drc_check.HERE = previous_here

            self.assertEqual(netlist.read_text(), "existing notes\n")

    def test_failed_sweep_write_does_not_update_notes(self):
        board = FakeBoard()
        writes = 0

        def writer(_board, path, _units, _keep):
            nonlocal writes
            writes += 1
            if writes == 1:
                pathlib.Path(path).write_text("DRC clean")
                return True
            return False

        pcbnew = FakePcbnew(board, writer)
        with tempfile.TemporaryDirectory() as directory:
            pcb_dir = pathlib.Path(directory) / "pcb"
            pcb_dir.mkdir()
            docs = pathlib.Path(directory) / "docs"
            docs.mkdir()
            netlist = docs / "netlist.md"
            netlist.write_text("existing notes\n")
            previous_here = drc_check.HERE
            drc_check.HERE = str(pcb_dir)
            try:
                with self.assertRaises(drc_check.DRCReportError):
                    drc_check.run("board.kicad_pcb", str(pcb_dir / "drc.rpt"), True, pcbnew)
            finally:
                drc_check.HERE = previous_here

            self.assertEqual(netlist.read_text(), "existing notes\n")

    def test_clean_report_and_connectivity_publish_measured_notes(self):
        board = FakeBoard()
        reports = iter((
            "DRC clean",
            "[clearance]\n actual 0.18 mm\n[hole_clearance]\n actual 0.24 mm\n",
        ))

        def writer(_board, path, _units, _keep):
            pathlib.Path(path).write_text(next(reports))
            return True

        pcbnew = FakePcbnew(board, writer)
        with tempfile.TemporaryDirectory() as directory:
            pcb_dir = pathlib.Path(directory) / "pcb"
            pcb_dir.mkdir()
            docs = pathlib.Path(directory) / "docs"
            docs.mkdir()
            netlist = docs / "netlist.md"
            netlist.write_text("netlist\n")
            previous_here = drc_check.HERE
            drc_check.HERE = str(pcb_dir)
            try:
                drc_check.run("board.kicad_pcb", str(pathlib.Path(directory) / "drc.rpt"), True, pcbnew)
            finally:
                drc_check.HERE = previous_here

            result = netlist.read_text()
            self.assertIn("0.1800 mm", result)
            self.assertIn("0.2400 mm", result)
            self.assertIn("0.11 mm", result)
            self.assertIn("0.45 mm diameter, 0.22 mm drill", result)
            self.assertIn("DRC error gate and", result)


if __name__ == "__main__":
    unittest.main()
