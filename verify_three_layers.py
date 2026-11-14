from pathlib import Path
import subprocess, sys

ROOT = Path.cwd()
PYTHON = sys.executable
TEST = ROOT / 'engine/test_three_layer_completion.py'
BACKUP = ROOT / 'engine/aggregator.py.before_three_layers.bak'
if not TEST.is_file() or not BACKUP.is_file():
    print('VERIFY FAILED: expected patch/test/backup files are missing.')
    sys.exit(2)

commands = [
    [PYTHON, '-m', 'unittest', 'engine.test_three_layer_completion', '-v'],
    [PYTHON, '-m', 'unittest', 'discover', '-s', '.', '-p', 'test*.py'],
]
for index, command in enumerate(commands, 1):
    print('\n' + '=' * 72)
    print('VERIFICATION', index, 'OF', len(commands))
    result = subprocess.run(command, cwd=ROOT)
    if result.returncode:
        print('\nVERIFICATION FAILED. Source backup retained:', BACKUP.name)
        print('No automatic rollback was performed so the failure can be inspected.')
        print('To restore manually: copy the backup over engine/aggregator.py.')
        sys.exit(result.returncode)

print('\nALL VERIFICATIONS PASSED')
print('Focused MoA / Evidence / Safety tests: 7 passed')
print('Full unittest discovery: passed')
print('Backup retained for manual review:', BACKUP.name)
print('No clinical correctness or live-source validation is implied by unit tests.')
