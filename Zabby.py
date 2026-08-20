import os
import sys
import rumps
import pickle
import datetime
import webbrowser
import validators
import zabbix_utils
from pathlib import Path
from playsound3 import playsound
from AppKit import NSAttributedString
from Cocoa import (NSFont, NSFontAttributeName,
    NSColor, NSForegroundColorAttributeName)
from PyObjCTools.Conversion import propertyListFromPythonCollection

# see setup.py for build instructions
# rumps documentation https://rumps.readthedocs.io/en/latest/index.html

class Namespace: pass

title_menu = "%s"
title_problems = "Problems: %s"
title_hosts = 'Hosts: %s'
title_unsupported = "Unsupported: %s"
z_status_good = "🟢"
z_status_warn = "🟠"
z_status_bad = "🔴"
z_status_error = "⁉️"

script_directory = Path(__file__).resolve().parent
prefs_fyle = rumps.application_support('zabby') + '/zabby.prefs'
zabby_icon = str(script_directory) + '/zabby_logo.png'

# Connection test result strings, formatted for attention
attributes = propertyListFromPythonCollection({
    NSFontAttributeName: NSFont.fontWithName_size_("Monaco", 18.0),
    NSForegroundColorAttributeName: NSColor.systemRedColor()}
    , conversionHelper=lambda x: x)
conn_invalid_url = NSAttributedString.alloc().initWithString_attributes_("Invalid URL; please try again", attributes)
conn_connect_fail = NSAttributedString.alloc().initWithString_attributes_("Could not connect to URL", attributes)
conn_login_fail = NSAttributedString.alloc().initWithString_attributes_("Login Test failed", attributes)
conn_invalid_token = NSAttributedString.alloc().initWithString_attributes_("Invalid token format", attributes)

attributes = propertyListFromPythonCollection({
    NSFontAttributeName: NSFont.fontWithName_size_("Monaco", 18.0),
    NSForegroundColorAttributeName: NSColor.systemGreenColor()}
    , conversionHelper=lambda x: x)
conn_succeeded = NSAttributedString.alloc().initWithString_attributes_("Connection Test Succeeded!", attributes)

global prefs
global prefs_recalculated

def load_default_prefs():
    prefs = Namespace()
    # Define default preferences
    prefs.zabbix_url = ""
    prefs.zabbix_token = ""
    prefs.update_interval = 10
    prefs.false_alarm_delay = 30
    prefs.min_prob_severity = 4
    prefs.prob_severities = list(range(prefs.min_prob_severity, 6))
    #prefs.prob_severities = [4, 5]
    prefs.z_warn_threshold = 5
    prefs.include_suppressed_problems = False
    prefs.alert_sound = f'{script_directory}/dohh.wav'
    prefs.victory_sound = f'{script_directory}/woohoo.mp3'
    prefs.webbrowser = 'firefox'
    # Values we re-calculate based on saved Preferences
    prefs_recalculated = Namespace()
    # problem.get 'suppressed' param possible values:
    # None - returns all problems
    # True - only returns Suppressed problems
    # False - only returns UNsuppressed problems
    # Need to use "None" when we want "All" else "False"
    prefs_recalculated.suppressed_problems = False
    return prefs, prefs_recalculated


def load_prefs():
    # Load preferences from file
    global prefs
    global prefs_recalculated
    prefs, prefs_recalculated = load_default_prefs()
    if os.path.isfile(prefs_fyle):
        try:
            with open(prefs_fyle, 'rb') as infyle:
                prefs_from_fyle = pickle.load(infyle)
                for p in dir(prefs_from_fyle):
                    if not p.startswith('__') and p in dir(prefs):
                        if p in ['alert_sound', 'victory_sound'] and not os.path.isfile(getattr(prefs_from_fyle, p)):
                            # File not found; skip it and use default
                            pass
                        elif p in ['include_suppressed_problems']:
                            if getattr(prefs_from_fyle, p):
                                # Set to "None" when pref is True
                                prefs_recalculated.suppressed_problems = None
                        else:
                            setattr(prefs, p, getattr(prefs_from_fyle, p))
        except:
            print("Failed to load preferences")
            print(sys.exc_info[0])
            print(sys.exc_info[1])
    return prefs, prefs_recalculated


def save_prefs():
    try:
        with open(prefs_fyle, 'wb') as outfyle:
            pickle.dump(prefs, outfyle, pickle.HIGHEST_PROTOCOL)
    except:
        print("Failed to save preferences")
        print(sys.exc_info[0])
        print(sys.exc_info[1])


# # prefs need to be loaded here bc they are referenced in the below functions
prefs, prefs_recalculated = load_prefs()


def login_to_zabbix(url=prefs.zabbix_url, token=prefs.zabbix_token):
    zabby = zabbix_utils.ZabbixAPI(url=url)
    zabby.login(token=token)
    return zabby


def test_login(url=prefs.zabbix_url, token=prefs.zabbix_token):
    success = False
    try:
        testy = zabbix_utils.ZabbixAPI(url=url)
        if token is not None:
            # Validate URL only without token
            testy.login(token=token)
            testy.check_auth()
        success = True
    except:
        # that didn't work, ok
        pass
    return success


class ZabbixStatusMenu(rumps.App):
    def __init__(self):
        global zabby
        super(ZabbixStatusMenu, self).__init__(title_menu % z_status_good)
        self.icon = zabby_icon
        # Set some starter values
        self.num_problems = 0
        self.num_unsupported = 0
        self.menu_items = []
        self.hostids = []
        self.unsupported_tracker = dict()
        # Create menu items
        self.menu_problems = rumps.MenuItem(title_problems % self.num_problems)
        self.menu_items.append(self.menu_problems)
        self.menu_unsupported = rumps.MenuItem(title_unsupported % self.num_unsupported)
        self.menu_items.append(self.menu_unsupported)
        self.menu_hosts = rumps.MenuItem(title_hosts % len(self.hostids))
        self.menu_items.append(self.menu_hosts)
        self.menu_ps_all = rumps.MenuItem(title="All", callback=self.set_problem_severities)
        self.menu_ps_one = rumps.MenuItem(title="1 - Information", callback=self.set_problem_severities)
        self.menu_ps_two = rumps.MenuItem(title="2 - Warning", callback=self.set_problem_severities)
        self.menu_ps_three = rumps.MenuItem(title="3 - Average", callback=self.set_problem_severities)
        self.menu_ps_four = rumps.MenuItem(title="4 - High", callback=self.set_problem_severities)
        self.menu_ps_five = rumps.MenuItem(title="5 - Disaster", callback=self.set_problem_severities)
        self.min_severity_menu = [self.menu_ps_all, self.menu_ps_one, self.menu_ps_two,
                                  self.menu_ps_three, self.menu_ps_four, self.menu_ps_five]
        self.menu_items.append({'Configure...':
            [rumps.MenuItem('Connection', callback=self.config_connection_details),
             {"Prob. Min Severity": self.min_severity_menu }
             ]})
        # TODO - Add Config screens for remaining preferences
        self.menu=self.menu_items
        self.set_problem_severities(None)
        # Test login, and log in
        if not test_login():
            # Bring up Connection config if login failed
            self.config_connection_details()
        else:
            zabby = login_to_zabbix(url=prefs.zabbix_url, token=prefs.zabbix_token)

    def set_problem_severities(self, min):
        global prefs
        # function runs when first loading but passes None
        if min is not None:
            # Set based on which menu item was selected
            if min.title.startswith("All"):
                prefs.min_prob_severity = 0
            elif min.title.startswith("1"):
                prefs.min_prob_severity = 1
            elif min.title.startswith("2"):
                prefs.min_prob_severity = 2
            elif min.title.startswith("3"):
                prefs.min_prob_severity = 3
            elif min.title.startswith("4"):
                prefs.min_prob_severity = 4
            elif min.title.startswith("5"):
                prefs.min_prob_severity = 5
        prefs.prob_severities = list(range(prefs.min_prob_severity, 6))
        # Set the checkmark where appropriate
        self.menu_ps_all.state = 1 if prefs.min_prob_severity == 0 else 0
        self.menu_ps_one.state = 1 if prefs.min_prob_severity == 1 else 0
        self.menu_ps_two.state = 1 if prefs.min_prob_severity == 2 else 0
        self.menu_ps_three.state = 1 if prefs.min_prob_severity == 3 else 0
        self.menu_ps_four.state = 1 if prefs.min_prob_severity == 4 else 0
        self.menu_ps_five.state = 1 if prefs.min_prob_severity == 5 else 0
        save_prefs()

    def config_connection_details(self, idk=None):
        global prefs
        url_field = prefs.zabbix_url
        token_field = prefs.zabbix_token
        # Obtain URL, validate format and basic connectivity
        message = NSAttributedString.alloc().initWithString_('Please enter the URL of your Zabbix server')
        do_loop = True
        while do_loop:
            # Throw this in a loop so we can return test results
            url_window = rumps.Window(title='Zabbix URL',
                                  ok='Save', cancel='Cancel', dimensions=(500,50))
            url_window.icon = zabby_icon
            url_window.default_text = url_field
            url_window._alert.setAttributedInformativeText_(message)
            result = url_window.run()
            url_field = result.text.strip()
            if result.clicked == 1:
                # Save
                # Try to validate URL format
                if not validators.url(url_field):
                    message = conn_invalid_url
                # And test if we can reach the URL
                elif not test_login(url=url_field, token=None):
                    message = conn_connect_fail
                else:
                    # If we got here, everything's good, break the loop
                    do_loop = False
            else:
                # Cancel
                return
        message = NSAttributedString.alloc().initWithString_('Please enter the Zabbix API token ')
        do_loop = True
        while do_loop:
            token_window = rumps.Window(title='Zabbix Token',
                                      ok='Save', cancel='Cancel', dimensions=(500, 50))
            token_window.icon = zabby_icon
            token_window.default_text = token_field
            token_window._alert.setAttributedInformativeText_(message)
            result = token_window.run()
            token_field = result.text.strip()
            if result.clicked == 1:
                # Save
                # Try to validate token format
                if token_field is None or len(token_field) != 64 or not validators.base16(token_field):
                        message = conn_invalid_token
                # Then see if we can log in successfully
                elif not test_login(url=url_field, token=token_field):
                    message = conn_connect_fail
                else:
                    # If we got here, all OK
                    # Update and save preferences
                    # And break the loop
                    prefs.zabbix_url = url_field
                    prefs.zabbix_token = token_field
                    save_prefs()
                    do_loop = False
            else:
                # Cancel
                return
        global zabby
        zabby = login_to_zabbix(url=prefs.zabbix_url, token=prefs.zabbix_token)
        if len(self.hostids) == 0:
            self.get_host_ids()


    @rumps.clicked(title_problems % 0)
    def open_problems_url(self, idk=None):
        b.open_new_tab(zbx_problems_view)


    @rumps.clicked(title_unsupported % 0)
    def open_problems_url(self, idk=None):
        b.open_new_tab(zbx_unsupported_view)


    @rumps.clicked(title_hosts % 0)
    def open_hosts_url(self, idk=None):
        b.open_new_tab(zbx_hosts_view)


    @rumps.timer(prefs.update_interval * 20)
    def get_host_ids(self, idk=None):
        # Retrieve a list of host IDs to use as a filter cuz problem.get and item.get sometimes return
        # stuff belonging to deactivated hosts, grr.
        get_hosts = zabby.host.get(filter={'status': 0, 'maintenanceid': 0}, output=['hostid'], preservekeys=True)
        self.hostids = list(get_hosts.keys())
        self.menu_hosts.title = title_hosts % len(self.hostids)


    @rumps.timer(prefs.update_interval)
    def get_zabbix_values(self, idk=None):
        begin_count = self.num_problems + self.num_unsupported
        try:
            # debug_probs = zabby.problem.get(severities=prefs.prob_severities, hostids=self.hostids,
            #                                 suppressed=prefs_recalculated.suppressed_problems)
            # debug_probs_all = zabby.problem.get(hostids=self.hostids, recent=True)
            # Zabbix returns problems belonging to since-deactivated Triggers and Items, so
            # First retrieve all "Monitored" Triggers currently in Alert status:
            get_alert_trigs = zabby.trigger.get(monitored=True, filter={'value': 1}, output=['hostid'],
                                                preservekeys=True)
            # Then add it to filter
            probs = zabby.problem.get(objectids=list(get_alert_trigs.keys()), severities=prefs.prob_severities,
                                      hostids=self.hostids, suppressed=prefs_recalculated.suppressed_problems,
                                      time_till=int(datetime.datetime.timestamp(datetime.datetime.now()) - prefs.false_alarm_delay),
                                      countOutput=True)
            self.num_problems = int(probs)
        except:
            self.num_problems = -1
            print("Failed to get problems")
            print(sys.exc_info[0])
            print(sys.exc_info[1])
        self.menu_problems.title=title_problems % self.num_problems
        try:
            latest_ids = []
            # debug_unsubs = zabby.item.get(filter={'state': 1, 'status': 0}, hostids=self.hostids)
            get_unsubs = zabby.item.get(filter={'state': 1, 'status': 0}, hostids=self.hostids, output=["itemid"])
            # unsubs = zabby.item.get(filter={'state': 1, 'status': 0}, hostids=self.hostids, countOutput=True)
            # self.num_unsupported = int(unsubs)
            ## No timestamp associated with when an item becomes Unsupported so we have to track this ourselves
            for us in get_unsubs:
                latest_ids.append(us['itemid'])
                if us['itemid'] not in self.unsupported_tracker:
                    # Track each unsupported ItemID with the current time
                    self.unsupported_tracker[us['itemid']] = datetime.datetime.timestamp(datetime.datetime.now())
            # Remove any items from the tracker if they're no longer unsupported
            self.unsupported_tracker = {k: v for k, v in self.unsupported_tracker.items() if k in latest_ids}
            # Count how many items in the tracker are older than our false_alarm_delay
            self.num_unsupported = (
                len({k: v for k, v in self.unsupported_tracker.items()
                     if v < datetime.datetime.timestamp(datetime.datetime.now()) - prefs.false_alarm_delay}))
        except:
            self.num_unsupported = -1
            print("Failed to get unsupported items")
            print(sys.exc_info[0])
            print(sys.exc_info[1])
        self.menu_unsupported.title=title_unsupported % self.num_unsupported
        if self.num_unsupported < 0 or self.num_problems < 0:
            # Something broken
            self.title = title_menu % z_status_error
        elif self.num_problems + self.num_unsupported == 0:
            # No problems, all is well
            self.title = title_menu % z_status_good
        elif self.num_problems + self.num_unsupported <= prefs.z_warn_threshold:
            # A few problems
            self.title = title_menu % z_status_warn
        elif self.num_problems + self.num_unsupported > prefs.z_warn_threshold:
            # A lot of problems
            self.title = title_menu % z_status_bad
        if begin_count == 0 and self.num_problems + self.num_unsupported > begin_count:
            # Going from zero to more problems, make a sound
            playsound(prefs.alert_sound)
        elif begin_count > 0 and self.num_problems + self.num_unsupported == 0:
            # Going from problems to zero make a sound
            playsound(prefs.victory_sound)


if __name__ == "__main__":
    b = webbrowser.get(prefs.webbrowser)
    # Hyperlinks to Zabbix views
    # TODO - Make these reflect saved preferences (e.g. severity)
    zbx_problems_view = f'{prefs.zabbix_url}/zabbix.php?show=3&name=&severities%5B0%5D=0&severities%5B1%5D=1&severities%5B2%5D=2&severities%5B3%5D=3&severities%5B4%5D=4&severities%5B5%5D=5&age_state=0&age=0&show_symptoms=1&show_suppressed=1&acknowledgement_status=0&inventory%5B0%5D%5Bfield%5D=type&inventory%5B0%5D%5Bvalue%5D=&evaltype=0&tags%5B0%5D%5Btag%5D=&tags%5B0%5D%5Boperator%5D=0&tags%5B0%5D%5Bvalue%5D=&show_tags=3&tag_name_format=0&tag_priority=&compact_view=0&highlight_row=0&filter_name=&filter_show_counter=0&filter_custom_time=0&sort=clock&sortorder=DESC&acknowledged_by_me=0&show_opdata=1&groupids%5B%5D=0&hostids%5B%5D=0&triggerids%5B%5D=0&action=problem.view'
    zbx_unsupported_view = f'{prefs.zabbix_url}/zabbix.php?name=&evaltype=0&tags%5B0%5D%5Btag%5D=&tags%5B0%5D%5Boperator%5D=3&tags%5B0%5D%5Bvalue%5D=&show_tags=3&tag_name_format=0&tag_priority=&state=1&show_details=1&filter_name=&filter_show_counter=0&filter_custom_time=0&sort=name&sortorder=ASC&groupids%5B%5D=0&hostids%5B%5D=0&action=latest.view'
    zbx_hosts_view = f'{prefs.zabbix_url}/zabbix.php?name=&ip=&dns=&port=&status=-1&evaltype=0&tags%5B0%5D%5Btag%5D=&tags%5B0%5D%5Boperator%5D=0&tags%5B0%5D%5Bvalue%5D=&maintenance_status=1&filter_name=&filter_show_counter=0&filter_custom_time=0&sort=name&sortorder=ASC&show_suppressed=0&groupids%5B%5D=0&action=host.view'
    ZabbixStatusMenu().run()
