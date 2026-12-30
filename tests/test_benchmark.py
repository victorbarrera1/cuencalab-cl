import datetime as dt
import unittest
from cuencalab.benchmark import _features, _fit, _dot, evaluate, score, select_basins

class BenchmarkTests(unittest.TestCase):
    def test_mae_and_skill(self):
        result=score([2,4],[1,6])
        self.assertEqual(result['mae_m3s'],1.5)
        self.assertAlmostEqual(result['skill_vs_mean'],-0.5)
    def test_features_use_past_only(self):
        dates=[dt.date(2000,1,1)+dt.timedelta(days=i) for i in range(40)]
        s=list(map(float,range(40)))
        f1=_features(s,35,dates);s[35:]=[999.0]*5;f2=_features(s,35,dates)
        self.assertEqual(f1,f2)
        self.assertEqual(f1[1],34.0)
    def test_selection_is_coverage_then_lexical(self):
        dates=[dt.date(1990,1,1)+dt.timedelta(days=i) for i in range(100)]
        values={'9':[1.]*100,'2':[1.]*91+[None]*9,'1':[1.]*89+[None]*11}
        selected=select_basins(dates,values,{'2':{'gauge_name':'two'},'9':{'gauge_name':'nine'}},n=2)
        self.assertEqual([x['gauge_id'] for x in selected],['2','9'])

    def test_selection_ignores_future_availability(self):
        dates=[]; day=dt.date(1990,1,1)
        while day<=dt.date(2016,12,31):
            dates.append(day); day+=dt.timedelta(days=1)
        cut=next(i for i,d in enumerate(dates) if d>dt.date(2008,11,24))
        values={'1':[1.0]*cut+[None]*(len(dates)-cut),'2':[1.0]*len(dates)}
        selected=select_basins(dates,values,{},n=1)
        self.assertEqual(selected[0]['gauge_id'],'1')
    def test_evaluate_is_deterministic_and_chronological(self):
        dates=[];values={f'{i:07d}':[] for i in range(1,7)}
        day=dt.date(1990,1,1)
        while day<=dt.date(2016,12,31):
            dates.append(day)
            for i,g in enumerate(values):
                values[g].append(4+i+2*((day.timetuple().tm_yday%30)/30)+((day.year-1990)%5)*.1)
            day+=dt.timedelta(days=1)
        attrs={g:{'gauge_name':f'Cuenca {g}'} for g in values};attrs['_selection_candidates']={'count':6}
        a=evaluate(dates,values,attrs);b=evaluate(dates,values,attrs)
        self.assertEqual(a,b)
        self.assertEqual(len(a['basins']),6)
        self.assertEqual(a['split']['train_end'],'2008-11-25')
        self.assertTrue(all(w['dates'][0]==w['start'] for x in a['basins'] for w in x['weekly']))
        self.assertTrue(all(x['training_q10_m3s'] is not None for x in a['basins']))

if __name__=='__main__': unittest.main()
