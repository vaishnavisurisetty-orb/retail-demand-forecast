import pandas as pd
from pathlib import Path

p = Path(__file__).parent / 'results'
w = pd.read_csv(p/'sku_week_detail.csv', dtype={'sku':str})
weekly = pd.read_csv(p/'weekly_metrics.csv')
skus = pd.read_csv(p/'sku_metrics.csv',dtype={'sku':str})
a = w[w.model.eq('ARIMA')]
print('ARIMA weeks')
print(weekly[weekly.model.eq('ARIMA')].round(2).to_string(index=False))
print('Invoice flags')
print(pd.read_csv(p/'invoice_flags.csv').round(2).to_string(index=False))
print('SKU metrics')
print(skus.query("model=='ARIMA' and horizon==7").sort_values('absolute_error',ascending=False).head(10).round(2).to_string(index=False))
print('Excluding top SKU, by horizon')
print(skus.query("model=='ARIMA' and sku!='22197'").groupby('horizon')[['actual_units','signed_error']].sum().assign(bias=lambda df: 100*df.signed_error/df.actual_units))
print('Count of SKUs underforecast 4+, 5+, 6+, 7+, 8 windows')
print([int(a.groupby('sku')['error'].apply(lambda x: (x<0).sum()).ge(n).sum()) for n in range(4,9)])
for label, data in [('actual',a),('prior',w[w.model.eq('Seasonal naive')])]:
    for t in (0.15,0.25,0.35):
        pre = '' if label=='actual' else 'prior_'
        flag=data[pre+'largest_invoice_units'].gt(data.invoice_p95) & data[pre+'largest_invoice_share'].ge(t)
        error_measure=data.shortfall if label=='actual' else data.error.clip(lower=0)
        print(label,t,flag.sum(),data.loc[flag,'actual'].sum()/data.actual.sum(),error_measure[flag].sum()/error_measure.sum())
print('Top ARIMA shortfalls')
print(a.nlargest(10,'shortfall')[['week_start','sku','actual','forecast','error','largest_invoice_units','invoice_p95','largest_invoice_share','flag_large_invoice']].round(2).to_string(index=False))
print('Aggregate ARIMA for main sample')
print(a[['actual','error','absolute_error','shortfall']].sum(), a['error'].lt(0).sum())
print('Main conditional views')
for model,flag,error in [('ARIMA','flag_large_invoice','shortfall'),('Seasonal naive','prior_flag_large_invoice','over')]:
    m=w[w.model.eq(model)].copy()
    m['over']=m.error.clip(lower=0)
    print(model, m.groupby(flag).agg(n=('sku','size'),volume=('actual','sum'),net=('error','sum'),error_units=(error,'sum'),error_windows=(error,lambda v:v.gt(0).sum())).round(2))
