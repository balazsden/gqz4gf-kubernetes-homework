# gqz4gfHW

A chart a feladat összes alkalmazáserőforrását telepíti: három Deployment,
két Service, két ConfigMap és egy autoscaling/v2 HPA. A névteret a
`helm upgrade --install --create-namespace` hozza létre; Namespace sablon nincs.

```bash
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace gqz4gf
./deploy.sh deploy -f experiments/initial.yaml -f experiments/low.yaml
./deploy.sh deploy -f experiments/low.yaml
./deploy.sh uninstall
```

Minden erőforrás `.Release.Namespace` értékét használja. A fő konfiguráció:

| Értékcsoport | Beállítások |
|---|---|
| `python` | image repository/tag/pullPolicy, imagePullSecrets, kezdeti replikák, Service-port, CPU/memória requests/limits |
| `hpa` | minReplicas, maxReplicas, cél CPU%, visszaskálázási stabilizáció |
| `nginx` | hivatalos image, replikák, HTML-revízió, Service-típus/NodePort, DNS resolver, requests/limits |
| `loadGenerator` | replikák, requests/limits, időköz, számítási idő, párhuzamosság |

A 2.0 a végleges alapverzió, az `experiments/initial.yaml` az 1.0 kezdőállapotot
adja a méréshez. A generátor alapbeállításai 1 s időköz, 5 s számítás és 3
párhuzamos kérés. A kis terhelésű profil alkalmas nyugalmi bemutatóra.

A HTML és az Nginx-konfiguráció a `files/` könyvtárból kerül a ConfigMapbe;
módosításuk nem igényel új Nginx-képet. A két konfigurációfüggő Deployment
checksum-annotációval automatikusan újraindul ConfigMap-változáskor. A
`subPath` mount önmagában nem frissítené a már futó konténer fájlját.

Az Nginx a backend Service teljes DNS-nevét futás közben oldja fel, 5 s
cache mellett. Ez tiszta újratelepítéskor is követi a megváltozó ClusterIP-t.
A `clusterDomain` és `nginx.dnsResolver` más klaszterhez felülírható.
A readiness a továbbított `/health`, a liveness a saját `/nginx-health`
útvonalat ellenőrzi.

A backend első telepítéskor `python.replicas` (2) példánnyal indul, upgrade
esetén a `lookup` a meglévő Deployment aktuális, HPA által kezelt replikaszámát
tartja meg. Offline `helm template` esetén lookup-eredmény nincs, ezért a
kezdeti érték renderelődik. A JSON-séma a fő számértékeket ellenőrzi.

A backend 5 s `preStop` várakozással időt hagy a régi Service-végpontok
kivezetésére, mielőtt a Gunicorn leáll. A 70 s termination grace period
ezt és a folyamatban lévő legfeljebb 15 s számítás befejezését is lefedi.

Az eltávolítás nem törli a névteret. Más névtérhez `NAMESPACE=masik-nev ./deploy.sh`
használható. Az erőforrásnevek a feladat előírásai szerint állandók, ezért
névterenként egy példány telepíthető ezekkel a nevekkel.
