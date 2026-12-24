# App-Upload

Upload-Seite und JSON-API für `.apk` und `.ipa`, komplett auf GitHub.
Die Dateien liegen in Releases, Seite und API auf GitHub Pages.

## Einrichten

1. Öffentliches Repo mit Standard-Branch `main` anlegen.
2. **Settings → Pages → Source: GitHub Actions** wählen.
3. Alle Dateien hochladen, auch den versteckten Ordner `.github`.
   Lief der Workflow schon vor Schritt 2, unter **Actions → Publish → Run workflow** neu starten.
4. Unter **GitHub → Settings → Developer settings → Fine-grained tokens** ein Token erstellen:
   nur dieses Repo, Berechtigung **Contents: Read and write**.
5. `https://USER.github.io/REPO/` öffnen, Token eingeben, Datei hochladen.

Das Token gehört nie ins Repo. Wer es hat, kann den Inhalt des Repos ändern.

## API

Lesen, ohne Token:

| Adresse | Inhalt |
| --- | --- |
| `/api/apps.json` | alle Apps, neueste zuerst |
| `/api/latest/android/PAKETNAME.json` | neueste APK |
| `/api/latest/ios/BUNDLE-ID.json` | neueste IPA |

Hochladen, zum Beispiel aus einer CI (bis 2 GB):

```bash
GITHUB_TOKEN=... ./scripts/upload.sh USER/REPO app.apk "Was ist neu"
```

Löschen: das Release auf GitHub löschen. Seite und API aktualisieren sich danach selbst.

## Hinweise

- Alles ist öffentlich, auch die hochgeladenen Apps.
- „Installieren“ klappt auf dem iPhone nur, wenn die IPA mit einem Ad-hoc-Profil
  (Gerät registriert) oder Enterprise-Profil signiert ist.
- Android fragt beim ersten Mal, ob Apps aus dieser Quelle installiert werden dürfen.
