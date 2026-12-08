# Turn on Windows downloads for Outlier

1. Wait for the signed Windows installer and the install, update and GPU test results required by the Windows ship plan. From the Outlier app repo, run `windows_ship.py` with the folder that holds the signed installer and its updater signature. Use the Mac feed for the same release.
   The site gate expects the published installer filename to have hyphens, as in `Outlier-<version>-x64-setup.exe`.

   ```sh
   python3 scripts/windows_ship.py /path/to/artifacts --feed-in /path/to/mac/latest.json --feed-out /path/to/review/latest.json
   ```

2. In this site repo, fill in `data/windows_release.json` from the tool's output. Copy `version`, `sha256` and `bytes` as shown, and put the reported `url` in `installer_url`. Use a number for `bytes` and strings for the other three values. Leave `live` set to `false` until the signed file and feed are ready.
3. Change `"live": false` to `"live": true` and run these commands from the site repo root.

   ```sh
   python3 scripts/windows_switch.py
   git diff -- data/windows_release.json index.html download/index.html pricing/index.html llms.txt
   sh /Users/matthewkerr/ops/codex/gates/outlier-site-repo-gates.sh
   ```

4. Review the generated pages and the matching Windows update feed entry together. Confirm the Mac and Windows links point to the intended installers. After approval and a passing gate, the CEO deploys the site and feed together. Check the Windows download and update on a clean Windows profile after deploy.

The first release needs a paired generator and test update. `typed_url_pages.py` still builds the Mac pages, and the page tests still pin the Mac download links and treat every current-version string on the download page as part of the Mac version bump.

For later releases, copy in the new installer details and run the switch again. To take down Windows downloads, set `live` back to `false`, run the switch and gate again, and review the rollback before deploy.

The switch checks the form of the version, URL, checksum and byte count locally. The Windows ship checks verify the signed file itself.
