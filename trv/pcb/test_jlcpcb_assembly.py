import importlib.util
import pathlib
import tempfile
import unittest


MODULE_PATH = pathlib.Path(__file__).with_name("jlcpcb_assembly.py")
spec = importlib.util.spec_from_file_location("jlcpcb_assembly", MODULE_PATH)
jlcpcb_assembly = importlib.util.module_from_spec(spec)
spec.loader.exec_module(jlcpcb_assembly)


class JLCPCBAssemblyTests(unittest.TestCase):
    def test_current_exports_have_guarded_catalog_ids_and_exclude_wirepads(self):
        pcb_dir = pathlib.Path(__file__).parent
        with tempfile.TemporaryDirectory() as output:
            jlcpcb_assembly.convert(
                pcb_dir / "bom.csv", pcb_dir / "trv-pos.csv", pathlib.Path(output)
            )
            rows = jlcpcb_assembly.read_csv(
                pathlib.Path(output) / "bom.csv",
                jlcpcb_assembly.OUT_BOM_FIELDS,
            )
            placements = jlcpcb_assembly.read_csv(
                pathlib.Path(output) / "cpl.csv",
                jlcpcb_assembly.OUT_CPL_FIELDS,
            )
            parts = {
                ref: row["LCSC Part #"]
                for row in rows
                for ref in row["Designator"].split()
            }
            self.assertEqual(parts["J7"], "C165948")
            self.assertEqual(parts["U1"], "C5366877")
            self.assertEqual(parts["U3"], "C513306")
            self.assertEqual(parts["R12"], "C3037440")
            self.assertEqual(parts["C3"], "C5672")
            self.assertEqual(parts["C5"], "C5672")
            self.assertNotIn("J8", parts)
            self.assertNotIn("J4", parts)
            self.assertEqual(len(rows), 15)
            self.assertTrue(all(row["LCSC Part #"] for row in rows))
            self.assertNotIn("J8", {row["Designator"] for row in placements})
            self.assertNotIn("J4", {row["Designator"] for row in placements})

    def test_catalog_id_requires_exact_reference_value_and_footprint(self):
        self.assertEqual(
            jlcpcb_assembly.verified_part_number(
                ["U1"], "ESP32-C6-WROOM-1-N8", "ESP32-C6-WROOM-1"
            ),
            "C5366877",
        )
        self.assertEqual(
            jlcpcb_assembly.verified_part_number(
                ["U1"], "ESP32-C6-WROOM-1-N4", "ESP32-C6-WROOM-1"
            ),
            "",
        )
        self.assertEqual(
            jlcpcb_assembly.verified_part_number(
                ["C3"], "22u 10V", "C_1206_3216Metric_Pad1.33x1.80mm_HandSolder"
            ),
            "C5672",
        )
        self.assertEqual(
            jlcpcb_assembly.verified_part_number(
                ["C3"], "22u 6.3V", "C_1206_3216Metric_Pad1.33x1.80mm_HandSolder"
            ),
            "",
        )


if __name__ == "__main__":
    unittest.main()
