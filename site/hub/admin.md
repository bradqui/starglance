---
description: "How to run your Star Citizen org's Starglance fleet, including members and roles, invites, Discord sign-in, ranks, wings, problem reports, and settings."
---

# Admin

You manage the fleet from **your name → Admin** on the hub's page. You can also get there from Starglance's fleet view, where **your name → Admin** opens it in its own window, already signed in ([Inside Starglance](/fleet/fleet-page#inside-starglance)). Everything on this page works in both.

## Members

This lists everyone in the fleet, with their linked PCs and whether they're live. You can make someone a **Member**, an **Officer**, or an **Admin**. **Suspend** keeps a person from signing in or sending anything until you restore them, and **Remove** takes them out of the fleet and deletes their PCs and history. If somebody's [own layouts and themes](/fleet/fleet-page#everyone-s-own-look) don't belong on your fleet's page, **Hide look** puts them back to the usual look for everyone but them.

Officers help run the fleet, but they can't touch members, invites, keys, or settings. You choose what they can do under **Settings → What officers can do**. They can plan [ops](/fleet/ops) and name their commanders, start, change, and close wings, and add and remove people in any wing. All of those start out on.

![Admin → Members](/shots/app/hub-admin-members.jpg)

## Ranks

You can set up your org's own ranks, like Admiral, Captain, and Lieutenant. List them from highest to lowest, and give each one a name, a 2 to 4 letter short form that shows next to people's names, and the level it gives, which is member, officer, or admin. **Start from a sample** gives you something to edit, and the arrows move ranks up and down. Under **New members**, choose the rank people start at, if any. Nothing changes until you choose **Save ranks** at the bottom.

Once you have ranks, you can pick one for each person in the Members tab, and their rank sets their level. If you change a rank's level, it changes for everyone who has it. If you pick a level for someone directly, they lose their rank, and if you delete a rank, the people who had it keep their level. The hub won't let you make a change that leaves the fleet without an admin.

Ranks show up next to names on the roster, the cards, and an op's Readiness view, and **Group by → Rank** lists the fleet by them.

![Admin → Ranks](/shots/app/hub-admin-ranks.jpg)

## Invites

Choose how many people can use an invite, how long it lasts, and whether it makes them a member, an officer, or an admin. You can add a note so you can tell your links apart. **Create** gives you the link to send, and it's only shown that once. You can revoke any invite that's still open.

![Admin → Invites](/shots/app/hub-admin-invites.jpg)

A new member opens the link in a browser on their gaming PC and joins, and then the page walks them through downloading Starglance and linking the PC ([Joining a fleet](/fleet/joining)).

<img src="/shots/app/hub-join.jpg" alt="An invite, as a new member sees it" style="max-width: 480px">

## Problem reports

When a member sends a [problem report](/guide/problem-reports) to the fleet's admins, it shows up here, and the tab shows how many are new.

- **View** shows what they wrote and every file in the report.
- **Download** saves the report's `.zip`.
- **Open a GitHub issue** opens the project's bug form with everything filled in and marks the report as forwarded. You still need to attach the file you downloaded.
- You can set a status to keep track of a report, or **Delete** it. They're deleted after 30 days anyway, unless you change `HUB_REPORT_RETENTION_DAYS`.

![Admin → Reports](/shots/app/hub-admin-reports.jpg)

The hub never sends anything to GitHub by itself. An issue is only opened when you do it, from your own browser and GitHub account.

## Wings

Wings are your org's squadrons, and they're under **your name → Wings** on the fleet page. To start one, give it a name, a 2 to 4 letter tag, a color, a short description, a link to its Discord voice channel, and a lead. Officers can start them too if you let them. The lead takes it from there and can change its details, add people, and let in anyone who asks to join. Members can be in several wings and pick which one they fly with.

**Pick-up wings** are for one night. Anyone can join one, and it closes when everyone leaves or has been offline for 2 hours. You choose who can start them under **Settings**. There's more in [The fleet page](/fleet/fleet-page#wings).

## Integrations

You can make API keys here for a Discord bot, a stream overlay, or a script. A key can read the roster and anyone's live state, follow events like warnings, kills, contracts, and quantum jumps as they happen, and hand out invites. That's enough to build a `!fleet` command, readiness checks, or alerts. Give the key a name and choose what it can do (**Read the fleet**, **Create invites**). The key is only shown once, and deleting it cuts it off. The [API reference](https://github.com/bradqui/starglance/blob/main/docs/HUB_API.md) has everything it can do.

## Settings

This is where you'll find:

- The org's name
- What officers can do
- Who can start pick-up wings, which can be everyone, officers and admins, or just admins
- [FleetYards](/fleet/fleetyards), where you enter your fleet's name to see who owns what and to plan ops by kind of ship
- **Ship models**, which shows real models on the fleet page. Each visitor's browser loads them from FleetYards after they say yes. If you turn it off, everyone sees a generic ship
- **Members' own looks**, which shows people's cards and dashboards the way they made them, if they chose to share that. If you turn it off, everyone gets the usual look
- Discord and the org's data
- Which version the hub runs, and **Restart the hub**, for when something on it is stuck. Everyone reconnects by themselves within a few seconds, and nothing is lost

Choose **Save** at the bottom when you're done. It tells you when you have changes to save.

![Admin → Settings: what officers can do, and pick-up wings](/shots/app/hub-admin-settings.jpg)

### Your data

**Download everything** saves the whole hub as one file, which is a zip with `hub.sqlite3` in it. It has your members, linked PCs, invites, settings, event history, problem reports, and the layouts and themes members gave the fleet, and every token and key in it is only a hash. You can keep it as a backup or use it to move to your own hub. Put it in the new hub's data folder before its first start, and have your members link their PCs to the new address. Their accounts and history will already be there.

### Hosted orgs

If someone else runs your hub for you (the Starglance project [does that for free](/hub/hosting)), the sign-in page says **Hosted by** with their name and a link to their privacy and terms, and Settings has a **Hosting** section. **Ask to close this org** asks them to delete the org and everything in it, and you type the org's name to confirm. Download your data first if you want to keep it. You can take the request back until they act on it. You won't see this on a hub you run yourself, because you can just stop it.

Under **This hub**, you can ask them to put your hub on Beta, which gets new versions early. They back it up first and switch it the next time they update it. To come back, you wait until a Stable release is newer than your beta, or ask them to restore the backup, which loses what changed since. It doesn't affect your members' apps. Each member [picks their own channel](/guide/updates#stable-and-beta), and the Members tab shows which version each of them has.

### Discord

You don't need Discord, because everything works with invites and codes. If you'd like to use it, connect your org's own Discord application and server under **Admin → Settings → Discord**:

1. Go to [discord.com/developers](https://discord.com/developers/applications), choose **New Application**, and name it after your org. Members will see the name when they sign in.
2. On its **OAuth2** page, add the redirect that the Settings page shows, which is your hub's address followed by `/auth/discord/callback`. Then copy the **Client ID** and **Client Secret** into Settings.
3. In Discord, turn on **Developer Mode** under User Settings → Advanced. Right-click your server's icon and choose **Copy Server ID**. If you want to use a member role, go to Server Settings → Roles, right-click the role, and choose **Copy Role ID**.
4. Choose **Save**. The hub checks the Client ID and secret with Discord. It never shows the secret again, but you can type a new one to change it.

This works the same way whether you run the hub or someone [hosts it for you](#hosted-orgs). If you run it yourself, set `HUB_SECRET_KEY` too ([Setting up a hub](/hub/running)). It encrypts the Discord tokens the hub keeps for checking roles, and Settings shows whether it's on.

Once Discord is connected:

- Invite pages offer **Join with Discord**. Members can also connect Discord under **Your account** and then sign in with it anywhere.
- Members who connected Discord are suspended if they lose your server's member role, and restored if they get it back.
- The sign-in and invite pages explain what the hub does with what Discord asks for. It only uses the member's name, avatar, and roles in your server.
- You can let anyone with the role join without an invite, under **Admin → Settings**. Then all you have to do is post the hub's address in your Discord, and members can sign in and set up Starglance from there.
