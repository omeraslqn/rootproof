import time,sys; sys.path.insert(0,sys.argv[1]); from live import ask,follow; import subprocess
def viks(): return [l[:140] for l in subprocess.run(['ps','-axo','pid,ppid,command'],capture_output=True,text=True).stdout.splitlines() if (l.split()[2].endswith('arm64') and l.split()[0] not in('2551','2574')) or 'ui.worker' in ' '.join(l.split()[2:6]) or l.split()[2].endswith('caffeinate')]
for first,gaps in ((3.5,[.3,.3]),(3.5,[.2,.2]),(3.3,[.3,.3]),(4,[.3,.3]),(3.5,[.3,.3]),(3.5,[.5,.5]),(3.4,[.15,.15]),(3.6,[.3,.3])):
    st,r=ask('POST','/api/start',{'case_id':'case-dmfo','mode':'playbook'}); id=r['id']; time.sleep(first); out=[]
    for g in [0,*gaps]: time.sleep(g); out.append(ask('POST','/api/stop',{})[0])
    s=follow(id); time.sleep(1.5); print('first',first,out,s['state'],s['note']); print('   LEFT',viks())
