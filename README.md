# ABC Island Lingo

ABC Island Lingo teaches Papiamento to English, Dutch, and Spanish speakers. It is a free download. Units 1 and 2 are free. Later units unlock with a one-time premium purchase through RevenueCat.

The app runs on iOS and Android with Capacitor, and the same UI runs in the browser for development.

On the start screen, after choosing English, Dutch, or Spanish, the learner picks Aruba Papiamento or Bonaire/Curaçao Papiamentu. The choice is stored on the device and can be changed later in Profile. Lessons, flashcards, the word bank, conversations, and culture phrases follow the selected spelling.

## Stack

Capacitor 8, Vite, React 19, TypeScript, Tailwind CSS, and Zustand. Progress, the display name, streak, and XP are stored on the device.

## Scripts

```bash
npm install
npm run dev
npm run lint
npm run build
npx cap sync
```

`npm run build` typechecks and writes the web app to `dist`. `npx cap sync` copies that build into the iOS and Android projects.

## Send a build to TestFlight

There is no Mac in this setup. GitHub builds the iOS app when you ask it to.

1. Open the repository on GitHub and choose Actions.
2. Choose **iOS TestFlight** in the left column.
3. Choose **Run workflow**. Leave the branch as the one you want to ship.
4. The build number box can stay empty. Empty uses the number already in Xcode, which is **18** for this release. Type a higher whole number only when Apple says that build was already uploaded.
5. Run it.

The workflow builds the web app, syncs the iOS project, archives it without signing, signs the IPA with Apple's cloud-managed App Store distribution, and uploads that build to TestFlight. It does not submit the app for App Store review. A fresh runner does not create an Apple Development certificate.

It uses the GitHub-hosted `macos-15` runner. The `macos-26` label never started a machine on this account, and `macos-latest` points at that same image, so neither is used. `macos-15` opens Xcode 16.4 by default, and App Store Connect rejects that older SDK. The workflow switches to the newest Xcode 26 installed on the image before it archives. The iOS deployment target stays **15.0**, which is the oldest target Xcode 26 accepts.

Signing uses the App Store Connect API key already stored as these four repository secrets, and no others: `ASC_KEY_ID`, `ASC_ISSUER_ID`, `ASC_KEY_P8_BASE64` (the `.p8` file as one line of base64), and `APPLE_TEAM_ID`. The key needs the Admin role so the export step can use cloud-managed distribution signing. The bundle id is `com.papiamentolearn.app`. The marketing version is **1.0.5**. Purchases use StoreKit and RevenueCat. The old `com.apple.developer.in-app-purchase` entitlements key is not used, because automatic signing cannot put that key in a profile.

This app uses Swift packages, so the workflow does not install CocoaPods.

## Submit iOS 1.0.5 for App Review

**iOS App Store submit 1.0.5** is a separate manual workflow. It does not build or upload a binary. GitHub only offers **Run workflow** after this file is on the default branch, `main`, so the pull request that adds it has to be merged first. Merging does not submit the app.

1. Open the repository on GitHub and choose Actions.
2. Choose **iOS App Store submit 1.0.5**.
3. Choose **Run workflow** on `main`.
4. Leave mode as **status** and type anything in the confirmation box to read the version, the build processing state, and the iPhone 6.9" screenshot sets. That changes nothing.
5. To submit, set mode to **submit** and type `submit-1.0.5` in the confirmation box.

A submit run creates App Store version 1.0.5 when no editable 1.0.5 exists, sets What's New for English (U.S.), Dutch, and Spanish (Mexico) from `app-store/ios/1.0.5/whats-new`, attaches build 18 after Apple finishes processing it, and sends that version to App Review. Screenshots stay the existing iPhone 6.9" images under `app-store/ios/1.0.4/screenshots`. Release stays manual: Apple holds an approved 1.0.5 until a separate release run. It does not change price, availability, or in-app purchases.

To publish an approved build that Apple is holding for the developer, set mode to **release** and type `release-1.0.5`. That releases only iOS version 1.0.5, and only while its state is Pending Developer Release.

## Versions for this release

- iOS marketing version **1.0.5**, build **18**
- Android `versionName` **1.0.5**, `versionCode` **10**
- npm package version **1.0.5**

Android `versionCode` **10** is the next Play upload after **9**. The public `versionName` is **1.0.5**, matching iOS. The Play listing icon is `store/google-play-icon-512.png`, the same ABC mark as the launcher. Nothing here was submitted to the stores.

## Update lessons and the phrase of the week

Extra lessons, extra dictionary words, and the phrase of the week live in one text file:

`content/remote.json`

The app already contains a copy of that file, so the phone works with no network. On launch it also asks GitHub for the same file:

`https://raw.githubusercontent.com/biohackfrequencies/Abc-Island-Lingo/main/content/remote.json`

That address is the file on the public `main` branch. No separate website is required. GitHub Pages was not used, because Pages needs an extra setting. This file is edited in the browser and the app reads the text directly.

If the download works, the app saves it on the device and uses it offline next time. If the phone is offline, or the file is not valid, the app keeps the last good copy. If there is no saved copy yet, it uses the copy that shipped inside the app.

The file is words and lesson questions only. The app does not download or run code from it. That stays within Apple guideline 2.5.2.

### How to publish a change

1. On GitHub, open `content/remote.json` on the `main` branch.
2. Click the pencil to edit it.
3. Commit the change to `main`.
4. Open the app again. The new phrase and lessons show up after the download. GitHub can take a few minutes to serve the new file.

Keep lesson and word ids the same once people may have finished them. New ids must start with `remote-` and use only lowercase letters, numbers, and hyphens. Set `"premium": false` for a free lesson and `"premium": true` for a lesson that needs the one-time purchase.

Question types the app already knows how to show:

- `multiple-choice` and `translate`: `options` is the list of answers, and `answer` is one of those options.
- `spelling`: `answer` is what the learner should type. Do not include `options`.
- `order`: `options` is the words in the correct order, and `answer` is those words joined with spaces.

### Example

```json
{
  "phraseOfTheWeek": {
    "papiamento": "Kon ta bai?",
    "en": "How are you?",
    "nl": "Hoe gaat het?",
    "es": "¿Cómo estás?"
  },
  "vocabulary": [
    {
      "id": "remote-dushi-korsou",
      "papiamento": "Dushi Kòrsou",
      "en": "Sweet Curaçao",
      "nl": "Lief Curaçao",
      "es": "Dulce Curazao",
      "partOfSpeech": "phrase"
    }
  ],
  "lessons": [
    {
      "id": "remote-greeting",
      "title": "Kon ta bai?",
      "premium": false,
      "level": "A1",
      "description": {
        "en": "A short greeting you can use this week.",
        "nl": "Een korte groet voor deze week.",
        "es": "Un saludo corto para esta semana."
      },
      "questions": [
        {
          "type": "multiple-choice",
          "prompt": {
            "en": "How do you say “How are you?”",
            "nl": "Hoe zeg je “Hoe gaat het?”",
            "es": "¿Cómo se dice “¿Cómo estás?”?"
          },
          "options": ["Kon ta bai?", "Bon nochi", "Masha danki"],
          "answer": "Kon ta bai?"
        }
      ]
    }
  ]
}
```

## Seasonal lessons

The Christmas and New Year lesson is retired. The bundled file is empty:

`content/seasonal.json`

```json
{ "lessons": [] }
```

Older installed apps still download `https://biohackfrequencies.github.io/Abc-Island-Lingo/seasonal.json`, which is `docs/seasonal.json` on `gh-pages`. That website file must also be `{ "lessons": [] }`. An empty lesson list is valid, so those apps cache it and stop showing the holiday banner and the reachable lesson. An invalid or missing file would make them keep the last copy, including the holiday lesson. This repository change does not publish that website file.

## Phrase audio

A play button shows on a lesson question and on a flashcard when an MP3 exists for that phrase. The file name is the phrase id:

`https://biohackfrequencies.github.io/Abc-Island-Lingo/audio/bas-1.mp3`

On the website that path is `docs/audio/bas-1.mp3` in the `gh-pages` branch. A file in `public/audio/` with the same name is used first and still plays offline. If neither file is there, or the phone is offline and there is no local file, the button stays hidden.

The lines to record are in `docs/audio-recording-script.csv`. One row is one file. The printable one-take script, in that same order and in batches of 50, is `docs/audio-reading-script.md` and `docs/audio-reading-script.pdf`. Say the Papiamentu column. The English column is the meaning, not something to read aloud. Record a person. Do not use a text-to-speech voice. Papiamentu is not supported by commercial voices, and Meta MMS is not licensed for this app.

`tools/split_phrase_recording.py` cuts one long take on the pauses and names each MP3 with the CSV id. The report says when the count does not match.

Regenerate the CSV, the reading script, and the PDF after vocabulary changes:

```bash
npx tsx scripts/export-audio-script.ts
```
