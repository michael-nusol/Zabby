from setuptools import setup
# rumps documentation: https://rumps.readthedocs.io/en/latest/index.html
# py2app documentation: https://py2app.readthedocs.io/en/latest/

# Update the stuff below with:
# DATA_FILES = any additional files
# OPTIONS:  packages - any needed packages installed via pip
# then to build, via command line:

## cd <this directory>
## rm -rf build dist
## path/to/.venv/bin/python setup.py py2app
## Grab the .app bundle from dist directory

APP = ['Zabby.py']
DATA_FILES = ['dohh.wav', 'woohoo.mp3', 'zabby_logo.png']
OPTIONS = {
    'argv_emulation': True,
    'plist': {
        'LSUIElement': True,
    },
    'iconfile': 'ZabbyIcon.icns',
    'packages': ['rumps', 'zabbix_utils', 'playsound3', 'validators'],
}

setup(
    app=APP,
    data_files=DATA_FILES,
    options={'py2app': OPTIONS},
    setup_requires=['py2app']
)