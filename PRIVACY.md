# OpenMAD privacy policy

OpenMAD has no accounts, no telemetry and no analytics. It talks to
your keyboard over USB and keeps everything else on your PC.

## What stays on your PC

- Profiles, app-trigger rules and settings are stored in
  %APPDATA%\OpenMAD. Uninstalling leaves this folder in place so
  your profiles survive a reinstall. Delete it by hand to remove
  them.
- The configurator is a web page served by OpenMAD itself on
  127.0.0.1. It can only be reached from your own PC.
- Automatic profile switching reads the name of the program in the
  foreground to pick a profile. That name is only compared with
  your rules and is never stored or sent anywhere.

## What goes over the internet

1. Update check (on by default, can be turned off). A few seconds
   after OpenMAD starts, and when you open the configurator, it
   asks GitHub for the latest release:
   https://api.github.com/repos/Acciaw/OpenMAD/releases/latest
   The request carries no information about you, your keyboard or
   your settings. Like any web request, it reveals your IP address
   to GitHub, whose privacy statement applies:
   https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement
   To turn it off, untick "Check for updates automatically" during
   setup, or untick "Check for updates on startup" later in the
   configurator's Settings.

2. Update download, only when you click Update. The new installer
   is downloaded from the OpenMAD releases on GitHub and checked
   against the checksum GitHub publishes before it runs.

3. Links you click. "Update firmware", the Ko-fi button and "Send a
   board report" open in your browser. A board report opens a
   pre-filled GitHub issue that you can read and edit; nothing is
   sent unless you submit it yourself.

Nothing else is sent anywhere.

Questions: https://github.com/Acciaw/OpenMAD/issues
