import subprocess, json, logging, signal, threading, time, os
from logging import handlers

logger = logging.getLogger (__name__)
logging.basicConfig (
    handlers = [handlers.TimedRotatingFileHandler (
        os.path.expanduser ("~/Projects/linux-scripts/sway/focus_switch_logs/focus_switches.log"),
        when = "midnight"
    )],
    format = "%(created)f %(message)s",
    level = logging.INFO
)

signal.signal (signal.SIGUSR1, lambda *_: logger.info ("SUSPEND N/A N/A"))
logger.info ("STARTUP N/A N/A")

window = {"change": None}
count = 0 # Debugging
prev_logmsg = None
ignore = [
    "Picture-in-picture",
    "fullscreen_layer_shell",
    "Ulauncher - Application Launcher"
]
if not os.path.exists ("/tmp/custom-sway-window"):
    os.mkdir ("/tmp/custom-sway-window")
space_esc = lambda s: s.strip ().replace (" ", "_")

def onlywindow ():
    global prev_logmsg
    pretty = subprocess.run (["swaymsg", "-pt", "get_tree"], capture_output = True)
    pretty.check_returncode ()
    pretty = [i [4 : ] for i in pretty.stdout.decode ().strip ().split ("\n") if i.startswith ("    ") or i.startswith ("  #")] + ["# EOF"]

    raw = subprocess.run (["swaymsg", "-rt", "get_tree"], capture_output = True)
    raw.check_returncode ()
    raw = json.loads (raw.stdout.decode ())

    borders, currentspaces, names = {}, {}, {}
    logmsg, workspace_name = "N/A", "N/A"
    def recurse_node (node, workspace = None):
        nonlocal borders, currentspaces, logmsg, names, workspace_name
        if node ["type"] == "workspace":
            workspace_name = node ["name"]
        if node.get ("focused") and node ["type"] != "workspace":
            if node.get ("app_id"):
                logmsg = f'{currentspaces [workspace_name]} {workspace_name} {space_esc (node ["app_id"])}'
            elif node.get ("window_properties", {}).get ("class"):
                logmsg = f'{currentspaces [workspace_name]} {workspace_name} {space_esc (node ["window_properties"] ["class"])}'
        if node ["type"] == "output" and "current_workspace" in node:
            currentspaces [node ["current_workspace"]] = node ["name"]
        if node ["name"] in ("__i3", "__i3_scratch"):
            return
        if not node ["nodes"] and "con" in node ["type"]:
            if "border" in node and node ["name"] not in ignore:
                borders [node ["id"]] = node ["border"]
            names [node ["id"]] = node ["name"]
        for i in node ["nodes"] + node ["floating_nodes"]:
            recurse_node (i, i ["name"] if i ["type"] == "workspace" else workspace) # Workspace is the parent workspace
    recurse_node (raw)
    if logmsg not in (prev_logmsg, "N/A"):
        logger.info (logmsg)
        prev_logmsg = logmsg

    allcontainers, workspace, containers, onlys, output = [], None, [], [], None
    for i in pretty:
        if i.startswith ("#"):
            if len (containers) == 1:
                onlys.append (containers [0])
            if workspace in currentspaces: # Workspace is visible
                with open ("/tmp/custom-sway-window/" + buffered_output, "w") as f:
                    if len (allcontainers) == 1 and allcontainers [0] in names:
                        f.write (names [allcontainers [0]])
            allcontainers, containers = [], []
            workspace = i.split () [2] [1 : -1] if i != "# EOF" else None
            buffered_output = output
        elif i.split () [1] == "output":
            output = i.split (" ") [2] [1 : -1]
        else:
            container = i.strip ().split (" ")
            num = int (container [0] [1 : -1])
            if container [1] == "con":
                if num in borders:
                    containers.append (num)
                allcontainers.append (num)

    _ = subprocess.run (["pkill", "-36", "waybar"])
    if window ["change"] != "focus":
        for k, v in borders.items ():
            if k in onlys:
                if v == "normal":
                    _ = subprocess.run (["swaymsg", f'[con_id="{k}"]', "border", "none"])
            elif v == "none":
                _ = subprocess.run (["swaymsg", f'[con_id="{k}"]', "border", "normal"])

def delay_onlywindow (delay):
    time.sleep (delay)
    onlywindow ()

while True:
    onlywindow ()
    t = threading.Thread (target = delay_onlywindow, args = (0.3, ))
    t.start ()
    window = subprocess.run (["swaymsg", "-t", "subscribe", '[ "window", "workspace" ]'], capture_output = True)
    window.check_returncode ()
    window = json.loads (window.stdout.decode ())