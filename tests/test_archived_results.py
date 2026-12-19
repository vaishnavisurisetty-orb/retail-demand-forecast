import unittest
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
class ArchivedResults(unittest.TestCase):
    def test_forecast_metrics(self):
        x = pd.read_csv(ROOT/'01_forecasting/results/forecasts.csv')
        x = x[(x.split=='holdout') & (x.lead_day<=14)]
        g=x.groupby(['model','sku','origin'])[['actual','forecast']].sum()
        w=(g.actual-g.forecast).abs().groupby('model').sum()/g.actual.groupby('model').sum()*100
        self.assertAlmostEqual(w['ARIMA'],53.37872218137357,places=6)
        self.assertAlmostEqual(w['Seasonal naive'],65.78859180231504,places=6)
        self.assertEqual(len(g.loc['ARIMA']),160)
    def test_diagnosis(self):
        x=pd.read_csv(ROOT/'02_error_diagnosis/results/sku_week_detail.csv')
        x=x[(x.model=='ARIMA')&(x.horizon==7)]
        self.assertEqual(len(x),160)
        self.assertAlmostEqual(x.loc[x.flag_large_invoice,'shortfall'].sum()/x.shortfall.sum(),.8322988495879936,places=8)
    def test_inventory(self):
        x=pd.read_csv(ROOT/'04_generalization/results/pairwise_stock_matches.csv')
        x=x[(x.cohort=='Active')&(x.evaluation_period=='June–July')&(x.model_a=='Seasonal naive')&(x.model_b=='Weekday mean')]
        self.assertEqual(len(x),3)
        gap=100*(x.stock_a-x.stock_b).abs()/((x.stock_a+x.stock_b)/2)
        delta=x.fill_b_pct-x.fill_a_pct
        self.assertTrue((gap<6).all())
        self.assertAlmostEqual(delta.min(),7.02458007385934,places=6)
        self.assertAlmostEqual(delta.max(),11.170233887940284,places=6)
    def test_source_counts(self):
        x=pd.read_csv(ROOT/'01_forecasting/results/data_audit.csv').set_index('metric').value
        self.assertEqual(int(x.raw_lines),1067371)
        self.assertEqual(int(x.eligible_lines)+int(x.excluded_lines),int(x.raw_lines))
if __name__=='__main__': unittest.main()
