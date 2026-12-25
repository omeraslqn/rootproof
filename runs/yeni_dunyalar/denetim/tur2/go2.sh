while pgrep -f "tur2.py /private/tmp/claude-501/s/649716099013/scratchpad/dunya_tur2 table" >/dev/null; do sleep 1; done
/Users/user/devpost/.venv/bin/python tur2.py /private/tmp/claude-501/s/649716099013/scratchpad/dunya_tur2 table N3 E > table2.log 2>&1
/Users/user/devpost/.venv/bin/python tur2.py /private/tmp/claude-501/s/649716099013/scratchpad/dunya_tur2 gate 'T|BUG|newer|include undated' 'T|SETTING|include undated' 'T|SETTING|parent to Inbox' 'E|SETTING|server zone=Australia/Sydney' 'E|SETTING|server zone=Pacific/Auckland' 'E|BUG|newer|server zone=NY' 'N3|SETTING|include undated' 'N3|SETTING|list the undated titles' 'D|BUG|newer|default column=Done' 'D|SETTING|columns by state' > gate.log 2>&1
/Users/user/devpost/.venv/bin/python tur2.py /private/tmp/claude-501/s/649716099013/scratchpad/dunya_tur2 sweep T > sweep.log 2>&1
/Users/user/devpost/.venv/bin/python tur2.py /private/tmp/claude-501/s/649716099013/scratchpad/dunya_tur2 sweep N3 > sweepN3.log 2>&1
/Users/user/devpost/.venv/bin/python tur2.py /private/tmp/claude-501/s/649716099013/scratchpad/dunya_tur2 sweep D > sweepD.log 2>&1
/Users/user/devpost/.venv/bin/python tur2.py /private/tmp/claude-501/s/649716099013/scratchpad/dunya_tur2 sweep E > sweepE.log 2>&1
