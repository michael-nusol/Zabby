# Zabby - The macOS Zabbix Status Menu

Zabby periodically checks your Zabbix server, keeping an eye out for new Problems or Unsupported Items.  When issues 
are found, an alert is sounded, and the status bubble changes color.  Click into the menu to see the number of current
problems and quickly open the corresponding status page in Zabbix.


![Screenshot of Zabby menu](doc_media/Zabby_menu_screenshot.png)

#### Runtime Requirements
* macOS (Tested with macOS 15 Sonoma)
* Access to a Zabbix server
* The URL of the Zabbix Server
* An [API Token](https://www.zabbix.com/documentation/current/en/manual/web_interface/frontend_sections/users/api_tokens) for your Zabbix user


#### Building Requirements
* Python 3 (Tested with 3.14)
* A Virtual Environment with these packages installed:
    * rumps
    * zabbix-utils
    * playsound3
    * validators
    * py2app
    * pyobjc-framework-cocoa


On first launch, or if Zabby cannot connect, it prompts for the Zabbix URL and API Token. These may be modified 
manually via the "Configure" menu.

Special thanks to the [rumps](https://github.com/jaredks/rumps) and [py2app](https://github.com/ronaldoussoren/py2app) 
teams for making this easy!


_All work is provided "AS IS”. Developer makes no warranties, express or implied, and hereby disclaims all 
implied warranties, including any warranty of merchantability and warranty of fitness for a particular purpose._<br>
_(In other words, we're not responsible if this formats your hard drive, kicks a puppy, starts a civil war, 
or otherwise misbehaves)_
