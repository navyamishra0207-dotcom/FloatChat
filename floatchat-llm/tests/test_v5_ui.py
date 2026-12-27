from streamlit.testing.v1 import AppTest
from unittest.mock import patch
import memory_store
from pathlib import Path
from tempfile import TemporaryDirectory
import json
def check():
    with TemporaryDirectory() as d,patch.object(memory_store,'DB',Path(d)/'test.sqlite'):
        a=AppTest.from_file('../app.py',default_timeout=120).run()
        a.checkbox[0].check().run()
        a.chat_input[0].set_value('Mean NOAA SST in the Bay of Bengal in 2024').run()
        assert not a.exception and not a.error
        print('SST',a.session_state.messages[-1]['response']['answer'][:66],flush=True)
        a.button(key='approve0').click().run()
        assert len(memory_store.entries())==1
        a.sidebar.button[0].click().run()
        a.chat_input[0].set_value('Mean NOAA SST in the Bay of Bengal in 2024').run()
        assert a.session_state.messages[-1]['response']['approved']
        a.chat_input[0].set_value('Repeat that').run()
        assert a.session_state.messages[-1]['response']['reused']
        a.checkbox[0].uncheck().run()
        assert not a.exception and not a.error
        cases=json.loads(Path('tests/fixtures/cases.json').read_text())
        for start in range(1,201,20):
            a.session_state.messages=[dict(question=cases[n-1]['q'],response=json.loads(Path(f'reports/evaluation/final_{n:03}.json').read_text(encoding='utf8'))) for n in range(start,start+20)]
            a.run()
            assert not a.exception and not a.error and len(a.chat_message)==40,start
            print('Rendered through',start+19,flush=True)
if __name__=='__main__':check()
