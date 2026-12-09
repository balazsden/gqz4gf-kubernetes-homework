# GQZ4GF - Kubernetes beadandó

Kétkomponensű webalkalmazás Nginx frontenddel, Python API-val, külön terhelésgenerátorral, CPU-alapú HPA-val és teljes Helm-életciklussal.

**Neptun:** GQZ4GF · **névtér:** `gqz4gf` · **Helm release:** `webapp` · **chart:** `gqz4gfHW`.

A mérési képernyőképek a [`docs/screenshots/`](docs/screenshots/) mappában találhatók.

## 1. Alkalmazás áttekintése

A frontend rövid, önálló HTML-fájl: világos háttér, legfeljebb 760 px széles, egyoszlopos elrendezés, egyszerű gombok és formázott JSON-válasz. Nem használ külső CSS-/JS-könyvtárat vagy CDN-t. A ConfigMap v1/v2 jelzése a konfiguráció revíziója; a kezdőképeken Python **1.0**, a képfrissítés és újratelepítés után **2.0** válaszol.

- Az Nginx hivatalos képből fut, ConfigMapből kapja a HTML-t és a proxybeállítást.
- A Flask backend `/api/message`, `/api/info`, `/api/compute` és `/health` végpontokat biztosít. A Gunicorn 2 workerrel és workerenként 2 szállal szolgál ki; a health kérés számítás közben is kiszolgálható.
- A `seconds` alapértéke 1; a felső korlát 15 másodperc. Hibás, negatív vagy nem véges érték HTTP 400-at ad. A számítás valódi CPU-munkát végez, monoton órával méri az időt.
- A külön Python terhelésgenerátor ugyanazt a képet használja `APP_MODE=load-generator` módban. A backend módja `APP_MODE=server`.

## 2. Architektúra

```mermaid
flowchart LR
  client["Böngésző / curl"] -->|"Node IP:31847"| nodeport["nginx-frontend\nNodePort :80"]
  nodeport --> nginx["Nginx Deployment\n1 replika"]
  cm["nginx-config\nHTML + nginx.conf"] -.-> nginx
  nginx -->|"Service DNS\npython-backend:5087"| svc["python-backend\nClusterIP :5087 → :5000"]
  svc --> backend["Python Deployment\n2–5 replika"]
  load["Python load generator\n1 replika; közös kép"] -->|"/api/compute"| svc
  lcm["load-generator-config"] -.-> load
  metrics["Metrics Server\nCPU / requests"] --> hpa["HPA\n50%; min 2, max 5"]
  hpa -.-> backend
```

Minden komponens a `gqz4gf` névtérben fut. A Service portja **5087**, a frontend NodePortja **31847**; a kiválasztáskor ez utóbbi szabad volt. Pod IP nincs a konfigurációba égetve. Az Nginx a backend Service teljes DNS-nevét futás közben oldja fel, 5 s DNS-cache mellett, így a Service újratelepítésekor változó ClusterIP-t is követi. A `nginx.dnsResolver` és `clusterDomain` Helm-értékekkel más klaszter DNS-beállításához igazítható. A frontend readiness próbája a továbbított `/health`, liveness próbája a saját `/nginx-health` útvonalat ellenőrzi. A feladatlap egyes táblázatainak `webapp` névtere és a telepítőpélda eltér a 2., 19. és 20. oldal Neptun-kódos előírásától; az egységes Neptun-névteret alkalmaztam, a `webapp` a release neve maradt.

## 3. Docker-kép készítése

Előfeltétel: Docker vagy kompatibilis képkészítő; a klaszterhez külön `kubectl` és Helm 3 szükséges. A klaszteren a Metrics Server már működött.

```bash
docker build -t ghcr.io/balazsden/gqz4gf-python-homework:2.0 ./python-app
docker push ghcr.io/balazsden/gqz4gf-python-homework:2.0
```

Az 1.0 alapverzió külön forrásmódosítással épül:

```bash
cp -r python-app /tmp/gqz4gf-python-v1
python3 scripts/prepare_v1.py /tmp/gqz4gf-python-v1/app.py
docker build -t ghcr.io/balazsden/gqz4gf-python-homework:1.0 /tmp/gqz4gf-python-v1
```

A [GitHub Actions munkafolyamat](.github/workflows/images.yml) az API-teszteket követően mindkét verziót megépíti és GHCR-re tölti. A két tag különböző forrást tartalmaz: 1.0 üzenete `Hello from Python!`, 2.0 üzenete `Hello from Python 2.0! Rolling update successful.`. Nem csak környezeti változóval történik a verzióváltás. A publikus képekhez nem kell pull secret. Más registryhez a chart repository és tag értékei felülírhatók; privát registryhez `python.imagePullSecrets` adható meg.

## 4. Kubernetes-telepítés YAML-manifesztumokkal

A Helm előtt külön YAML-ekkel is telepítettem az alkalmazást. A `k8s/` könyvtár nyolc önálló, konkrét namespace-t tartalmazó manifesztumot ad; a névtér külön jön létre.

A beadott alapmanifesztumok generátorbeállítása a feladat szerinti 1 s / 5 s / 3 kérés. A mérésben az alapmanifesztumok alkalmazása után külön ConfigMap-módosítás állította be a kis terhelést (20 s / 0,05 s / 1 kérés), majd újraindult a generátor.

```bash
kubectl create namespace gqz4gf
kubectl apply -f k8s/ -n gqz4gf
kubectl rollout status deployment/python-backend -n gqz4gf
kubectl get pods,services,hpa -n gqz4gf
curl http://<NODE-IP>:31847/api/message
```

A fenti URL-ben a `<NODE-IP>` a saját, hálózatról elérhető Kubernetes-node címe. A méréseknél a worker belső címét a jump hostról értem el. Ha a node csak a jump hoston keresztül érhető el, helyi SSH-alagút nyitható:

```bash
ssh -N -L 127.0.0.1:31847:<NODE-IP>:31847 -i <SAJAT-KULCS.pem> kube@<JUMP-HOST>
# Böngésző: http://127.0.0.1:31847
```

A kulcsfájl nem a repó része. A képernyőképeken látható `127.0.0.1` ezt az alagutat jelenti: az oldal a klaszter NodePortjáról érkezett.

**Váltás Helmre:** előbb távolítsd el a kézzel telepített nyolc erőforrást: `kubectl delete -f k8s/ -n gqz4gf`. Ezután futtasd a Helm-telepítést. Azonos nevekkel nem szabad a nyers YAML és a Helm állapotát összekeverni. A névtér megmarad.

## 5. Terhelésgenerálás

| ConfigMap-kulcs | Jelentés | Feladat szerinti alapérték |
|---|---|---|
| `BACKEND_URL` | Backend Service DNS-neve és portja | `http://python-backend:5087` |
| `REQUEST_INTERVAL` | Szünet a befejezett kéréscsoportok között, másodperc | 1 |
| `COMPUTE_DURATION` | Kérésenkénti számítás, másodperc | 5 |
| `CONCURRENT_REQUESTS` | Párhuzamos kérések száma | 3 |

A kliens `ThreadPoolExecutor` és `requests` használatával fut, naplózza az induló beállításokat, a válaszokat és a kapcsolati hibákat. Nem az Nginxet, hanem közvetlenül a Python Service-t terheli. A kéréseknek kapcsolódási és válaszidőkorlátjuk van; SIGTERM-re a generátor befejezi a folyamatban lévő csoportot és leáll.

| Profil | Időtartam | Párhuzamosság | Szünet |
|---|---:|---:|---:|
| Kis terhelés | 0,05 s | 1 | 20 s |
| Közepes terhelés | 0,5 s | 2 | 3 s |
| Nagy terhelés | 10 s | 10 | 1 s |
| Leállított terhelés | nincs kérés; 0 generátorreplika | - | - |

```bash
./deploy.sh deploy -f experiments/low.yaml
./deploy.sh deploy -f experiments/medium.yaml
./deploy.sh deploy -f experiments/high.yaml
./deploy.sh deploy -f experiments/idle.yaml
kubectl logs deployment/python-load-generator -n gqz4gf --tail=20
```

A környezeti változóként átadott ConfigMap-adat nem frissül automatikusan a futó konténerben. A chart konfigurációs checksum-annotációja a ConfigMap változásakor automatikus gördülő újraindítást okoz. Nyers YAML esetén: `kubectl rollout restart deployment/python-load-generator -n gqz4gf`.

## 6. Erőforrás-kezelés

| Komponens | CPU request | CPU limit | Memória request | Memória limit |
|---|---|---|---|---|
| Python backend | 100m | 500m | 128Mi | 256Mi |
| Nginx | 50m | 250m | 64Mi | 128Mi |
| Terhelésgenerátor | 50m | 200m | 64Mi | 128Mi |

A request az ütemezéshez figyelembe vett kapacitásigény és CPU-versenyben a relatív súly alapja. Nem azonos a tényleges fogyasztással vagy a felső korláttal. `100m` CPU 0,1 logikai CPU-t jelent. A CPU-limit fölötti igényt a kernel ütemezője korlátozza (throttling); ettől a konténer jellemzően nem áll le, a művelet lassul. A memória kemény korlátjának túllépésekor OOM-kill történhet, majd a restart policy újraindítja a konténert. OOM-helyzetet a feladatnak megfelelően nem idéztem elő.

A nagy terhelés során a Python backend végzi a számítást, ezért ennek kell a legtöbb CPU-t fogyasztania. A generátor főleg hálózati válaszra vár, az Nginx továbbít.

```bash
kubectl top pods -n gqz4gf
kubectl top nodes
```

## 7. HPA

Az `autoscaling/v2` API-jú `python-hpa` a `python-backend` Deploymentet célozza, minimuma 2, maximuma 5, célértéke az igényelt CPU 50%-a. Egy backend 100m requestje mellett az 50% cél kb. **50m/pod**. A százalék nem az 500m limithez és nem a node teljes CPU-jához viszonyít.

Az alapképlet `ceil(aktuális replikák × aktuális CPU% / cél CPU%)`, amelyet a min/max korlátok, tolerancia, hiányzó mérési adatok és stabilizáció módosítanak. A visszaskálázási stabilizáció 300 s, ezért a terhelés leállítása után a replikák nem azonnal csökkennek. Az induló `<unknown>` érték a friss Podok metrikáinak késleltetéséből adódhat.

```bash
kubectl get hpa -n gqz4gf -w
kubectl describe hpa python-hpa -n gqz4gf
```

A mérés 2 → 5 → 2 folyamatát a [HPA-diagram](docs/figures/hpa-timeline.svg) és a terhelési képernyőképek dokumentálják. A végső ellenőrzéskor a kívánt, Ready és HPA-aktuális replikaszám egyaránt 2 volt. Helm-frissítéskor a chart megőrzi a HPA által kezelt meglévő replikaszámot; új telepítéskor 2-ről indul.

## 8. Hibatűrés

A kísérletben egy Python Podot és az egyetlen Nginx Podot külön-külön töröltem. A törlés előtti és utáni Pod-neveket, Ready állapotokat és API-próbákat a [Python-helyreállítás](docs/screenshots/09-backend-recovery.png) és az [Nginx-helyreállítás](docs/screenshots/10-nginx-recovery.png) képernyőképei mutatják. Az elméleti kérdések külön [README.txt](README.txt) fájlban is szerepelnek.

A backend 5 másodperces `preStop` várakozással időt hagy a régi Service-végpontok kivezetésére. A mért 1.0 → 2.0 gördülő frissítés alatt **100/100 HTTP 200** választ kaptam. Az első válasz még az 1.0, az utolsó már a 2.0 üzenetét tartalmazta. Az összesítést a [gördülő frissítés képernyőképe](docs/screenshots/14-rolling-http.png) mutatja.

A Deployment a kívánt állapotot és a kiadások gördülő frissítését kezeli; ReplicaSetje gondoskodik a megfelelő számú Podról. A Service stabil cím és DNS-név mögé gyűjti a készen álló végpontokat. Egy Pod törlése nem törli a Deployment kívánt állapotát: a ReplicaSet pótpéldányt hoz létre. A HPA a Deployment replikaszámát kezeli, nem a törölt Podot támasztja fel. Egyetlen frontendpéldánynál a csere idején rövid kiesés lehetséges; ezt a helyreállítási kísérlet nem tekinti folyamatos magas rendelkezésre állásnak.

## 9. Helm telepítés, frissítés és eltávolítás

```bash
chmod +x deploy.sh
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace gqz4gf
# Feladat szerinti 1.0 kezdőverzió, kis kezdeti terheléssel:
./deploy.sh deploy -f experiments/initial.yaml -f experiments/low.yaml
# Végleges 2.0 alkalmazás (a values.yaml alapverziója), kis terheléssel:
./deploy.sh deploy -f experiments/low.yaml
helm list -n gqz4gf
helm status webapp -n gqz4gf
helm get values webapp -n gqz4gf
# Példa konfigurációfrissítésre:
./deploy.sh deploy -f experiments/low.yaml --set loadGenerator.config.requestInterval=25
# Eltávolítás és újratelepítés:
./deploy.sh uninstall
./deploy.sh deploy -f experiments/low.yaml
```

A paraméter nélküli `./deploy.sh` is a teljes alkalmazást telepíti/frissíti, a feladat szerinti 1/5/3 generátorbeállítással. Ez érdemi terhelést indít, ezért a klaszteren hagyott végső példány a külön kis terhelésű profilt használja. A `deploy.sh` Helm 3-at ellenőriz, `helm upgrade --install --create-namespace --wait --atomic` paranccsal dolgozik, és kiírja a release állapotát. Nem egy YAML-eket alkalmazó kubectl-wrapper. `NAMESPACE` és `RELEASE` környezeti változókkal a cél felülírható.

Az eltávolítás mind a nyolc chart-erőforrást és a Helm release titkait eltávolítja. A `--create-namespace` által létrehozott névtér nem chart-erőforrás, így **megmarad**; az alapértelmezett `kube-root-ca.crt` ConfigMap megmaradása is normális. Az újratelepítés ugyanazzal a paranccsal működik.

További chart-információ: [`helm/webapp/README.md`](helm/webapp/README.md).

## 10. Teszteredmények és beadási anyagok

A méréseket elvégeztem a megadott klaszteren, a saját `gqz4gf` névtérben. Mind a 12 terminálkép a parancsok végrehajtásakor, a **valódi interaktív SSH-munkamenet** Windows Terminal ablakáról készült, a távoli `kube@jump` prompttal. Az öt böngészőkép ugyanennek a mérésnek az élő alkalmazását mutatja.

### Frontend és backend-kommunikáció

Az Nginx oldaláról indított `/api/message` sikeres JSON-választ ad. Kezdetben ConfigMap v1 és Python 1.0 futott.

![Működő frontend és Python JSON-válasz](docs/screenshots/01-frontend-v1.jpg)

### Két különböző backend hostname

Ugyanazt a `/api/info` végpontot kérdezve két különböző, 1.0 verziójú Pod válaszolt. A pontos hostname-ok és válaszidők a képeken olvashatók.

![Az első backend Pod válasza](docs/screenshots/02-backend-a.jpg)

![A második backend Pod válasza](docs/screenshots/03-backend-b.jpg)

### CPU-számítás, CPU-fogyasztás és HPA-felskálázás

A böngészős `/api/compute` valódi CPU-munkát végez. A kis terhelés két Ready backendjét a nagy terhelés öt Ready backendje követi.

![CPU-számítás az élő frontendről](docs/screenshots/04-compute.jpg)

![Kis terhelés, két backend és CPU-/memóriametrikák](docs/screenshots/05-low.png)

![Nagy terhelés, öt backend és CPU-/memóriametrikák](docs/screenshots/07-high.png)

### HPA-visszaskálázás

A generátor leállítása és a stabilizációs idő után a HPA automatikusan visszaállította a backendet két Ready példányra.

![Automatikus visszaskálázás két backend replikára](docs/screenshots/08-downscale.png)

### Helm install és upgrade

A release első telepítése és sikeres második revíziója az élő terminálképen látható.

![Sikeres Helm install és upgrade](docs/screenshots/11-helm.png)

### Végleges ConfigMap v2 oldal

A teljes uninstall és újratelepítés után a végleges Python 2.0 alkalmazás maradt működésben.

![A végleges ConfigMap v2 frontend és Python 2.0 üzenet](docs/screenshots/17-frontend-v2.jpg)

| Követelmény | Dokumentáció és képernyőképek |
|---|---|
| API, Pod-nevek, számítás | [Frontend](docs/screenshots/01-frontend-v1.jpg), [első backend](docs/screenshots/02-backend-a.jpg), [második backend](docs/screenshots/03-backend-b.jpg), [számítás](docs/screenshots/04-compute.jpg) |
| Erőforrások és CPU-/memóriametrikák | [Kis](docs/screenshots/05-low.png), [közepes](docs/screenshots/06-medium.png), [nagy terhelés](docs/screenshots/07-high.png) |
| HPA felskálázás és visszaállás | [Öt replika](docs/screenshots/07-high.png), [két replika](docs/screenshots/08-downscale.png), [HPA-idődiagram](docs/figures/hpa-timeline.svg) |
| Pod-helyreállítás | [Python backend](docs/screenshots/09-backend-recovery.png), [Nginx frontend](docs/screenshots/10-nginx-recovery.png) |
| ConfigMap-frissítés | [Konfigurációfrissítés](docs/screenshots/12-configmap.png), [ConfigMap v2 oldal](docs/screenshots/17-frontend-v2.jpg) |
| 1.0 → 2.0 gördülő frissítés | [Új képtagek és API-válasz](docs/screenshots/13-image-update.png), [100/100 HTTP 200](docs/screenshots/14-rolling-http.png) |
| Helm install/upgrade/uninstall/reinstall | [Install és upgrade](docs/screenshots/11-helm.png), [uninstall](docs/screenshots/15-uninstall.png), [újratelepített végállapot](docs/screenshots/16-final.png) |
| Automatikus ellenőrzések | [GitHub Actions](https://github.com/balazsden/gqz4gf-kubernetes-homework/actions), [API-tesztek](tests/test_app.py) |

A `scripts/` könyvtár az 1.0 Python-kép forrását előállító segédprogramot tartalmazza; használatát a [scripts/README.md](scripts/README.md) ismerteti.

API-egységtesztek:

```bash
python3 -m pip install -r python-app/requirements.txt
python3 -m unittest discover -s tests -v
```

## Hivatkozások

- [Kubernetes HPA működése és CPU-metrikák](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/)
- [Kubernetes erőforrás-kezelés](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Helm 3 upgrade](https://helm.sh/docs/v3/helm/helm_upgrade/)
- [Helm 3 install és névtér létrehozása](https://helm.sh/docs/v3/helm/helm_install/)

- [Nginx DNS resolver](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver)
- [Nginx proxy_pass és változós feloldás](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
