"""limeboard-config cpu-budget levels, on a fake sysfs built from a Fairphone 2.

Run from the repository root: python3 -m unittest tests.test_cpu_budget
"""
import importlib.machinery
import importlib.util
import os
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.environ.get("LIMEBOARD_CONFIG",
                        os.path.join(HERE, "..", "limeboard-config", "limeboard-config"))

# /sys/kernel/debug/energy_model/cpu0/ps:*: frequency (kHz) and power (uW) of
# one CPU, read on a Fairphone 2 with kernel 6.12.120-citronics-lime-fp2-3.2.16
ENERGY_MODEL = [
    (300000, 115200), (422400, 162048), (652800, 250368), (729600, 279936),
    (883200, 356237), (960000, 396806), (1036800, 438600), (1190400, 528074),
    (1267200, 575395), (1497600, 727542), (1574400, 790675), (1728000, 925888),
    (1958400, 1151421), (2265600, 1498297),
]

# The default of /usr/libexec/citronics-power-budget, before and since 2.15
SCRIPT_BEFORE_2_15 = "set -u\nCPU_BUDGET_UW=3310000\n"
SCRIPT_SINCE_2_15 = "set -u\nDEFAULT_BUDGET_UW=3310000\nCPU_BUDGET_UW=\n"

EXPECTED = {
    "default": (1574, 790675 * 4),
    "medium": (1728, 925888 * 4),
    "high": (1958, 1151421 * 4),
    "yolo": (2265, 0),
}


def load_limeboard_config():
    loader = importlib.machinery.SourceFileLoader("limeboard_config", SCRIPT)
    spec = importlib.util.spec_from_loader("limeboard_config", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class CpuBudgetLevels(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.tmp.name
        self.lc = load_limeboard_config()
        model = os.path.join(root, "energy_model", "cpu0")
        for khz, uw in ENERGY_MODEL:
            state = os.path.join(model, f"ps:{khz}")
            os.makedirs(state)
            with open(os.path.join(state, "frequency"), "w") as f:
                f.write(f"{khz}\n")
            with open(os.path.join(state, "power"), "w") as f:
                f.write(f"{uw}\n")
        cpufreq = os.path.join(root, "cpufreq")
        for n in range(4):
            os.makedirs(os.path.join(cpufreq, f"policy{n}"))
        self.lc.ENERGY_MODEL = model
        self.lc.CPUFREQ = cpufreq
        self.lc.BUDGET_SCRIPT = os.path.join(root, "citronics-power-budget")

    def tearDown(self):
        self.tmp.cleanup()

    def budget_script(self, text):
        with open(self.lc.BUDGET_SCRIPT, "w") as f:
            f.write(text)

    def test_levels_with_citronics_lime_fp2_before_2_15(self):
        self.budget_script(SCRIPT_BEFORE_2_15)
        self.assertEqual(self.lc.level_budgets(), EXPECTED)

    def test_levels_with_citronics_lime_fp2_since_2_15(self):
        self.budget_script(SCRIPT_SINCE_2_15)
        self.assertEqual(self.lc.level_budgets(), EXPECTED)

    def test_no_levels_without_energy_model(self):
        self.budget_script(SCRIPT_SINCE_2_15)
        self.lc.ENERGY_MODEL = os.path.join(self.tmp.name, "missing")
        self.assertEqual(self.lc.level_budgets(), {})


if __name__ == "__main__":
    unittest.main()
