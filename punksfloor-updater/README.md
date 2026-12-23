# punksfloor-updater

Serves the CryptoPunks floor and last sale that `terminal_micropython.py` reads
from `http://www.punksfloorprice.com`:

    punksfloor:27.99 ETH punkslast:31.4 ETH

## How it works

- Cloud Scheduler calls this Cloud Run function every 20 minutes.
- The function gets the floor from CoinGecko's NFT API and the last sale from
  `PunkBought` events on the CryptoPunks contract, then writes `index.html` to
  the public bucket `www.punksfloorprice.com`.
- If a source fails, its previous value stays on the page. Failures are logged
  as `WARNING`.
- Route 53 (AWS) holds the DNS: `www` is a CNAME to `c.storage.googleapis.com`.
  Keep the Google verification TXT record too.

The page must stay on plain HTTP, because the terminals request `http://`.
Bucket hosting like this does not serve HTTPS.

## Test

Runs the terminal's own parser on a page built from live prices:

    python3 test_local.py

## Deploy

The bucket needs `index.html` as its main page and public read access
(`allUsers`: Storage Object Viewer). The service account needs Storage Object
User on the bucket and Cloud Run Invoker on the function.

    P=ctar-personal
    R=us-central1
    N=punksfloor-updater
    SA=$N@$P.iam.gserviceaccount.com

    gcloud functions deploy $N --gen2 --project $P --region $R \
      --runtime python312 --source . --entry-point update \
      --trigger-http --no-allow-unauthenticated --service-account $SA \
      --set-env-vars BUCKET=www.punksfloorprice.com \
      --memory 256Mi --timeout 90s --min-instances 0 --max-instances 1

First-time setup only, to create the schedule:

    URL=$(gcloud run services describe $N --project $P --region $R --format='value(status.url)')
    gcloud scheduler jobs create http $N --project $P --location $R \
      --schedule='*/20 * * * *' --uri="$URL" --http-method=POST \
      --oidc-service-account-email=$SA --oidc-token-audience="$URL"
