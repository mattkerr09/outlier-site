# Turn on Windows downloads for Outlier

1. Wait for the signed Windows installer and the install, update and GPU test results required by the Windows ship plan. From the Outlier app repo, run `windows_ship.py` with the folder that holds the signed installer and its updater signature. Use the Mac feed for the same release.
   The site gate expects the published installer filename to have hyphens, as in `Outlier-<version>-x64-setup.exe`.

   ```sh
   python3 scripts/windows_ship.py /path/to/artifacts --feed-in /path/to/mac/latest.json --feed-out /path/to/review/latest.json
   ```

2. In this site repo, fill in `data/windows_release.json` from the tool's output. Copy `version` and put the reported `url` in `installer_url`. Use the tagged download URL from `Outlier-host/outlier-app-releases` so the site's download counter can send visitors to it. Leave `live` set to `false` until the signed file and feed are ready. Keep the checksum and byte count with the Windows ship results.
3. Change `"live": false` to `"live": true` and run these commands from the site repo root.

   ```sh
   python3 scripts/windows_switch.py
   git diff -- data/windows_release.json index.html download/index.html pricing/index.html llms.txt
   sh /Users/matthewkerr/ops/codex/gates/outlier-site-repo-gates.sh
   ```

4. Review the generated pages and the matching Windows update feed entry together. Confirm the Mac and Windows links point to the intended installers. Check the Windows links through `/dl/outlier` and look for the placement tags ending in `-windows` in the download counter. After approval and a passing gate, the CEO deploys the site and feed together. Check the Windows download and update on a clean Windows profile after deploy.

TODO-CONFIRM Windows Pro features before launch. Section 3 of the Windows plan lists the models that ship and the hardware check for Quick and Core. Section 6 says the same licence works on Mac and Windows. The plan leaves the Windows Pro feature list open.

The first release needs a paired generator and test update. `typed_url_pages.py` still builds the Mac pages. The Mac version bump counts Windows release URLs as leftover Mac version strings, and the home link check expects nine Mac download slots.

For later releases, copy in the new installer details and run the switch again. To take down Windows downloads, set `live` back to `false`, run the switch and gate again, and review the rollback before deploy.

The switch checks the version, release tag and installer filename locally. The Windows ship checks verify the signed file itself.
