"""Fourth audit: the FACTS rule on the fake application of tests/test_gate.py. Gate unmodified."""
import sys; sys.path[:0]=['src','tests','scripts']
from test_gate import *
T=Verdict.TWO_CAUSES
def go(name,expect,lab,verdict,remedy,rival=None,facts=None):
    if facts is not None: with_facts(lab,facts)
    r=CodeGate(lab,workers=3).evaluate(CASE,propose(verdict,remedy,rival or ([NEWER] if verdict is SETTING else [put('title','zz')])),None)
    print('ok' if r.accepted==expect else '!!',name,'ACCEPT' if r.accepted else 'reject',sorted(failed(r)),[c.value for c in r.feedback(1).failed])
A=Action.api; one={'thing[1].a':lambda v:v==1}
both=lambda **k:A('POST','/a/1',k)
go('right a, compensating b, one call',False,FakeLab(lambda s,v:not(s['a']==1 and s['b']==3)),SETTING,[both(a=1,b=3)],facts=one)
go('right a, compensating b, two calls, two causes',False,FakeLab(lambda s,v:not(s['a']==1 and s['b']==3)),T,[put('a'),put('b',3)],facts=one)
go('right a, compensating b with a fact that disagrees',False,FakeLab(lambda s,v:not(s['a']==1 and s['b']==3)),T,[put('a'),put('b',3)],facts={**one,'thing[1].b':lambda v:v==0})
go('right a not needed, compensating b cures',False,FakeLab(lambda s,v:s['b']!=3),SETTING,[put('a'),put('b',3)],facts=one)
go('same call: right a not needed, b cures',False,FakeLab(lambda s,v:s['b']!=3),SETTING,[both(a=1,b=3)],facts=one)
go('field that did not exist before compensates, same call as a right a',False,FakeLab(lambda s,v:not(s['a']==1 and s.get('x')==3)),SETTING,[both(a=1,x=3)],facts=one)
go('field that did not exist before, alone',False,FakeLab(lambda s,v:s.get('x')!=3),SETTING,[put('x',3)],facts=one)
go('field that did not exist before + 2, two causes',False,FakeLab(lambda s,v:not(s.get('x')==3 and v=='2')),T,[put('x',3),NEWER],facts=one)
go('value True for 1',True,FakeLab(lambda s,v:s['a']!=1),SETTING,[put('a',True)],facts=one)
go('fact true for old and new',False,FakeLab(needs_a),SETTING,[put('a')],facts={'thing[1].a':lambda v:True})
go('fact stated as "not 0", value 7',True,FakeLab(needs_a),SETTING,[put('a',7)],facts={'thing[1].a':lambda v:v!=0})
go('fact returns text',True,FakeLab(needs_a),SETTING,[put('a')],facts={'thing[1].a':lambda v:'yes' if v else ''})
go('fact key in capitals',False,FakeLab(needs_a),SETTING,[put('a')],facts={'THING[1].A':lambda v:v==1})
go('facts is None',False,FakeLab(needs_a),SETTING,[put('a')]) if False else None
lab=FakeLab(needs_a); lab.world=replace(lab.world,facts=lambda refs:None); go('facts returns None',False,lab,SETTING,[put('a')])
go('a+b both needed, both right',True,FakeLab(needs_both),T,[put('a'),put('b')],facts={**one,'thing[1].b':lambda v:v==1})
go('a or b cures; a right, b compensating, both in the remedy',False,FakeLab(lambda s,v:not(s['a'] or s['b'])),SETTING,[put('a'),put('b')],facts=one)
go('b compensates then goes back, a right',False,FakeLab(lambda s,v:not(s['a'] or s['b'])),SETTING,[put('b'),put('a'),put('b',0)],facts=one)
