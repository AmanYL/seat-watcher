CMSC330 seat watcher

Checks Testudo every 15 minutes for open seats in CMSC330 sections 0101, 0102, 0103, 0105 and 0106 (Spring 2027), and sends a push notification to your phone when one opens.

Setup (about 10 minutes)
1. Get the notification app on your phone
Install ntfy (free; App Store or Google Play).
Tap + and subscribe to a topic name that's hard to guess, like cmsc330-yourname-8471. Anyone who knows the name can see your alerts, so don't use something obvious.
On iPhone, allow notifications when it asks.
2. Make a GitHub repo
Sign in at github.com (a free account is fine) → New repository.
Name it something like seat-watcher. Make it Public, since public repos get unlimited free Actions minutes. A private repo would use up the free 2,000 minutes/month in about 3 weeks. Nothing private is stored in the code.
Check Add a README file → Create repository.
3. Add the two files
Add file → Upload files, upload check_seats.py, then Commit changes.
Add file → Create new file. For the name, type exactly .github/workflows/check-seats.yml (the slashes create the folders). Paste in the contents of check-seats.yml, then Commit changes.
4. Add your ntfy topic as a secret

Settings → Secrets and variables → Actions → New repository secret

Name: NTFY_TOPIC
Secret: the topic name from step 1 (for example, cmsc330-yourname-8471)
5. Allow the workflow to save its state

Settings → Actions → General → Workflow permissions → select Read and write permissions → Save.

6. Test it

Actions tab → enable workflows if asked → Check CMSC330 seats → Run workflow.

Within a minute your phone should get "CMSC330 watcher is on" with the current seat counts for each section. If it does, you're done. It now runs on its own every 15 minutes, even with your laptop off.

When a seat opens you'll get an urgent "SEAT OPEN in CMSC330!" alert. Tapping it opens the course page on Testudo.

Good to know
If you get "watcher can't read Testudo" or no first alert, open Actions, click the latest run, and copy the log. Testudo may have changed its page layout, and the parser would need a small fix.
GitHub sometimes starts scheduled runs a few minutes late.
GitHub pauses scheduled workflows in repos that have had no activity for 60 days. If alerts stop, go to Actions and re-enable the workflow.
To stop it: Actions → Check CMSC330 seats → ⋯ → Disable workflow.
To watch different sections or terms: edit TERM and SECTIONS at the top of check_seats.py.
