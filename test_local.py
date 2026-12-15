"""Run in a separate process with python test_local.py."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import date

def run():
    from fastapi.testclient import TestClient
    from backend.main import app
    from backend.database import engine
    assert Path(engine.url.database).parent == Path(os.environ['FITNESS_PUBLIC_DATA_DIR'])
    with TestClient(app) as c:
        assert c.get('/api/meals').json() == c.get('/api/body').json() == []
        foods = c.get('/api/foods').json()
        rice = next(f for f in foods if f['name'] == '米饭')
        sample = dict(food_id=rice['id'], food_name='米饭', grams=150, meal_date=date.today().isoformat())
        assert c.post('/api/meals/manual', json={**sample, 'grams':0}).status_code == 422
        assert c.get('/api/meals').json() == []
        row = c.post('/api/meals/manual', json=sample)
        assert row.is_success, row.text
        print('食材',len(foods),'米饭',row.json()['grams'],row.json()['calories'])
        assert row.json()['calories'] == 174
        assert len(c.get('/api/meals').json()) == 1
        body = dict(log_date=sample['meal_date'],weight_kg=65)
        assert c.post('/api/body', json=body).is_success
        assert c.get('/api/body').json()[0]['weight_kg'] == 65
        assert c.delete('/api/meals/'+str(row.json()['id'])).is_success
        assert c.get('/api/meals').json() == []
    engine.dispose()

if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        os.environ['FITNESS_PUBLIC_APP_ROOT']=tmp
        os.environ['FITNESS_PUBLIC_DATA_DIR']=tmp
        os.environ['FITNESS_PUBLIC_DATABASE_URL']='sqlite:///'+(Path(tmp)/'test.sqlite3').as_posix()
        os.environ['FITNESS_PUBLIC_KEYRING_SERVICE']='fitness-tracker-test'
        try:
            run()
        finally:
            from backend.database import engine
            engine.dispose()
