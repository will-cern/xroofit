import math
import unittest
import ROOT


class TestZeroBkgBinSignificance(unittest.TestCase):
    def _build_workspace(self, n_bins=2, data_bin1=5.0, data_bin2=110.0):
        w = ROOT.xRooNode("RooWorkspace", "combined", "my workspace")
        w["pdfs/simPdf/SR"].SetXaxis(n_bins, 0, n_bins)

        # Bin 1: signal only (0 bkg)
        w["pdfs/simPdf/SR/bkg"].SetBinContent(1, 0.0)
        w["pdfs/simPdf/SR/sig"].SetBinContent(1, 5.0)
        w["pdfs/simPdf/SR"].SetBinData(1, data_bin1)

        if n_bins == 2:
            # Bin 2: signal + bkg with a dummy systematic on bkg so conditional fits still minimize an NP
            w["pdfs/simPdf/SR/bkg"].SetBinContent(2, 100.0)
            w["pdfs/simPdf/SR/bkg"].SetBinContent(2, 110.0, "alpha", 1.0)
            w["pdfs/simPdf/SR/bkg"].SetBinContent(2, 90.0, "alpha", -1.0)
            w["pdfs/simPdf"].pars()["alpha"].Constrain("normal")

            w["pdfs/simPdf/SR/sig"].SetBinContent(2, 10.0)
            w["pdfs/simPdf/SR"].SetBinData(2, data_bin2)

        # Multiply signal by POI normFactor 'mu'
        w["pdfs/simPdf/SR/sig"].Multiply("mu", "norm")
        return w

    def test_expected_significance_zero_bkg_bin(self):
        ROOT.gROOT.SetBatch(True)

        # Case 1: Default AsimovNullValFactor (= 0) -> minNll = +inf, sigma_mu = 0, ts_asymp(0) = +inf, pNull_asymp(0) = 0
        w0 = self._build_workspace()
        hp0 = w0["pdfs/simPdf"].nll("obsData").hypoPoint("mu", 0.0, 1.0)
        asimov_cfit_zero = hp0.asimov().cfit_null()
        p0_exp_zero = hp0.pNull_asymp(0)
        p0_obs_zero = hp0.pNull_asymp()

        self.assertEqual(hp0.asimov().fNullVal(), 0.0)
        self.assertEqual(asimov_cfit_zero.status(), 6)
        hist_labels = [asimov_cfit_zero.statusLabelHistory(i) for i in range(asimov_cfit_zero.numStatusHistory())]
        self.assertIn("NLL_NAN", hist_labels)
        self.assertFalse(any(lbl.startswith("Hesse") for lbl in hist_labels))
        self.assertTrue(math.isinf(asimov_cfit_zero.minNll()) and asimov_cfit_zero.minNll() > 0)
        self.assertEqual(hp0.sigma_mu().value(), 0.0)
        self.assertEqual(hp0.sigma_mu().error(), 0.0)
        self.assertTrue(math.isinf(hp0.ts_asymp(0).value()) and hp0.ts_asymp(0).value() > 0)
        self.assertEqual(hp0.ts_asymp(0).error(), 0.0)
        self.assertEqual(p0_exp_zero.value(), 0.0)
        self.assertEqual(p0_exp_zero.error(), 0.0)
        self.assertTrue(math.isinf(ROOT.RooStats.PValueToSignificance(p0_exp_zero.value())))
        self.assertEqual(p0_obs_zero.value(), 0.0)
        self.assertTrue(math.isinf(ROOT.RooStats.PValueToSignificance(p0_obs_zero.value())))

        # Case 2: Observed data has 0 events in the zero-bkg bin, excess in bin 2 -> finite obs p0, infinite exp Z
        w_zero_obs = self._build_workspace(n_bins=2, data_bin1=0.0, data_bin2=500.0)
        hp_zero_obs = w_zero_obs["pdfs/simPdf"].nll("obsData").hypoPoint("mu", 0.0, 1.0)
        obs_ts = hp_zero_obs.ts_asymp().value()
        self.assertGreater(obs_ts, 0.0)
        self.assertFalse(math.isinf(obs_ts))
        self.assertEqual(hp_zero_obs.sigma_mu().value(), 0.0)
        self.assertEqual(hp_zero_obs.pNull_asymp(0).value(), 0.0)
        self.assertAlmostEqual(
            hp_zero_obs.pNull_asymp().value(),
            ROOT.Math.gaussian_cdf_c(math.sqrt(obs_ts)),
            places=12,
        )

        # Case 3: Single-bin channel with 0 bkg (entire channel has 0 expected events at mu=0)
        w_onebin = self._build_workspace(n_bins=1, data_bin1=5.0)
        hp_onebin = w_onebin["pdfs/simPdf"].nll("obsData").hypoPoint("mu", 0.0, 1.0)
        onebin_cfit = hp_onebin.asimov().cfit_null()
        self.assertTrue(math.isinf(onebin_cfit.minNll()) and onebin_cfit.minNll() > 0)
        self.assertEqual(hp_onebin.sigma_mu().value(), 0.0)
        self.assertEqual(hp_onebin.pNull_asymp(0).value(), 0.0)
        self.assertEqual(hp_onebin.pNull_asymp().value(), 0.0)

        # Case 4: Non-zero AsimovNullValFactor = 1e-3 -> finite expected significance
        ROOT.gEnv.SetValue("XRooFit.AsimovNullValFactor", 1e-3)
        w1 = self._build_workspace()
        hp1 = w1["pdfs/simPdf"].nll("obsData").hypoPoint("mu", 0.0, 1.0)
        p0_exp_default = hp1.pNull_asymp(0)
        asimov_cfit_default = hp1.asimov().cfit_null()

        self.assertAlmostEqual(hp1.asimov().fNullVal(), 1e-3)
        self.assertEqual(asimov_cfit_default.status(), 0)
        self.assertFalse(math.isnan(p0_exp_default.value()))
        self.assertGreater(p0_exp_default.value(), 0.0)
        self.assertLess(p0_exp_default.value(), 1.0)


if __name__ == "__main__":
    unittest.main()
