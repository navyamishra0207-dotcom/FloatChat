from unittest.mock import patch
from research import research
from science_ten import questions
def show(bot,task,hits):
 print('Selected',task[:50])
 for h in hits:
  print(h['source'].split('/')[-1][:26],h['page'],h['text'].lower().find('between the halocline'),h['text'].lower().find('upwelling'),h['text'].lower().find('deeper layers'))
 return 'could not verify'
with patch('rag.explain',show):
 for i in [6,1,8,9]:
  research(None,questions[i])
