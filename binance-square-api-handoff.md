# Binance Square API handoff

The following commands use the Binance Square Open API key through an environment variable. Never commit the real key to the repository or paste it into chat.

```bash
export BINANCE_SQUARE_OPENAPI_KEY="REPLACEWITH_KEY"
node scripts/post-text.mjs --text "Post content here"
```

```bash
node scripts/post-text.mjs \
  --text "Article body here" \
  --title "Article title"
```

```bash
node scripts/post-image.mjs \
  --text "Post text here" \
  --images "./image1.png,./image2.png"
```

```bash
node scripts/post-image.mjs \
  --text "Article body here" \
  --title "Article title" \
  --cover "./cover.png"
```

```bash
node scripts/post-video.mjs \
  --video "./video.mp4" \
  --duration 7.5 \
  --text "Video description"
```

## Endpoint

```text
POST https://www.binance.com/bapi/composite/v1/public/pgc/openApi/content/add
```

Required header:

```text
X-Square-OpenAPI-Key: REPLACEWITH_KEY
```

## Security

Store the real value as a GitHub Actions secret named `BINANCE_SQUARE_OPENAPI_KEY`. The scripts also accept the supplied legacy name `BINANCESQUAREOPENAPIKEY`. Do not put the real key in this file, source code, commit messages, logs, or chat. Test with a harmless draft or low-impact post only after confirming the current API documentation and response schema.
