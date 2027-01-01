---
description: "Send a Starglance layout or theme to a friend as one small file, check what's in one before you add it, and back up everything you've made before you reinstall Windows."
---

# Sharing and backing up

If you've made a [layout](/guide/layouts) or a [theme](/guide/themes) you're happy with, you can save it as a file and send it to whoever you want. You can also save everything you've made in one file, which you'll be really glad you did if you ever have to reinstall Windows.

## Share a layout or a theme

1. Open **Settings → Layout** for a layout, or **Settings → Look** for a theme.
2. Click **⋯** next to it and pick **Share…**. There's a **Share…** button in the editor too.
3. If you want to send a layout and a theme together, pick the other one under **Include a theme** or **Include a layout**.
4. Check the picture, and then click **Save the file…**.

![The Share dialog for a layout: its picture, what the file carries, Made by, and Save the file](/shots/share-layout.jpg)

You get one small file that ends in `.starglance`, and you can send it the way you'd send any other file. If you're using a theme you made, it's already picked when you share a layout, so your layout looks the same on their screen. The themes that come with Starglance aren't in the list, because everybody already has them.

The file has what you see in the picture, and the picture itself, and nothing about you, your org, or your PC. The readings in the picture are made up. The names and text you typed on a layout go along with it, though, so take a look at those first. If you want people to know who made it, type a name in **Made by**.

If the person you want to send it to is in your fleet, you don't need a file. Pick **Can save** for that fleet under **Settings → Agent**, and they can [get it from the fleet page](/fleet/fleet-page#everyone-s-own-look).

## Open one somebody sent you

Click **Open a file…** next to **New layout** or **New theme** and pick the file. If you don't have any layouts of your own yet, pick **Custom** in **Settings → Layout** first, and the button shows up under it. Starglance shows you a picture of what's in it before it adds anything, and if you like it, click **Add it**. It never replaces something of yours. If you already have a layout with the same name, the new one gets a number after it.

A file can only have a list of settings in it, like where a gauge goes or what color it is. It can't have any code, and Starglance checks every one of those settings and leaves out whatever it doesn't recognize.

### Posting one in Discord

Discord doesn't know what a `.starglance` file is, so it just shows the name. Each file has a picture of what's in it, though, and a bot can post that for you. If you write bots, [Shared files](https://github.com/bradqui/starglance/blob/main/docs/FILES.md) has everything you need to read one. Files you save in Safari don't have the picture.

Somebody could swap the picture for a different one, so look at the one Starglance shows you before you add it. That one always comes from what's really in the file.

### Layouts with Actions buttons

Anyone can write "Lights" on a button that does something else, so Starglance lists what each button really does, using the game's own names. Take a second to read that list. The buttons use Starglance's own names and icons too, unless you switch on **Use their names and icons**.

<img src="/shots/tools/share-open.jpg" alt="Adding a shared layout: its picture, its name and who the file says made it, and the list of what its buttons do, by the game's own names" style="max-width: 420px">

Anything you can't take back, like ejecting, always gets a cover that you have to lift first, no matter how the person who made it set it up. The buttons follow all of the usual [Actions](/guide/actions) rules after that.

### Layouts for another screen

Every layout is made for one kind of screen, and Starglance tells you if a file's layout is for a different one than you're using. You can still add it, and then use **Copy for** in the editor to make a version that fits yours.

## Back up everything

Open **Settings → Agent** on your PC and find **Back up**. Click **Save…** and pick where the file goes. It has your layouts, your themes, your Actions pages, your [own languages](/guide/customize#designs-and-themes), and how that window looks, which is everything under Look, Layout, Display, and Alerts.

Keep it somewhere other than that PC, like a USB drive or your cloud storage. Updating or uninstalling Starglance leaves your things alone, but reinstalling Windows deletes all of it.

Your fleets and paired devices aren't in the file. They work because of keys that prove it's you, and I wouldn't want those sitting in a file that's easy to pass around. After you reinstall Windows, you'd link your fleet and pair your devices again.

## Restore a backup

1. Open **Settings → Agent**, find **Back up**, and click **Open…** next to **Restore a backup**.
2. Look over what it's about to do. Nothing changes until you click the button.
3. Click **Restore it**.

It adds what you're missing and skips what you already have. If you have something that's different from the one in the file, it asks if you want to **Keep mine**, **Use the file's**, or **Keep both**. **Restore the look settings** is a separate switch, and it starts off if you've already changed that window's settings.

If it wasn't what you wanted, **Undo the last restore** in the same spot takes you back to what you had. It only goes back one step.

## Tablets and phones

You can share and open layouts and themes on a device with [Full control](/guide/other-devices#full-control). Backups and language files are only on your PC.
