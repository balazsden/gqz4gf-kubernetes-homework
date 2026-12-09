GQZ4GF - Helyreállítási és erőforrás-kezelési magyarázat

1. Mi a Deployment szerepe?
A kívánt alkalmazásállapotot (Pod-sablon, replikaszám, frissítési stratégia)
deklarálja, és ReplicaSeteken keresztül gördülő frissítést, visszaállítást kezel.

2. Mi a ReplicaSet szerepe?
A selectorának megfelelő Podok számát a kívánt értéken tartja. Ha egy Podot
törlünk, másikat hoz létre a sablonból, új névvel és rendszerint új IP-vel.

3. Mi a Service szerepe?
Stabil DNS-nevet és virtuális hálózati címet ad a változó Podok fölé.
A készen álló végpontokhoz irányítja a forgalmat. A python-backend ClusterIP
Service belső kommunikációt, a nginx-frontend NodePort külső elérést ad.

4. Miért nem szűnik meg végleg az alkalmazás egy Pod törlésekor?
A Pod nem azonos a Deploymenttel. A Deployment és ReplicaSet kívánt állapota
megmarad, ezért a vezérlők új Poddal pótolják a hiányt. A Service az új, Ready
végpontot is elérhetővé teszi. Egyetlen Nginx-replikánál rövid kiesés lehet.

5. Mi történik a HPA replikaszámával Python Pod törlésekor?
A kézi Podtörlés önmagában nem változtatja meg a Deployment spec.replicas
értékét. A ReplicaSet pótolja a hiányzó Podot. A HPA továbbra is a CPU-mérés
és 2–5 korlát szerint szabályoz; hiányzó metrikánál óvatos döntést hozhat.
A tényleges Ready példányszám a csere alatt átmenetileg kisebb lehet.

6. CPU request és limit különbsége
A request a scheduler kapacitásszámításának és CPU-versenyben a súlyozásnak
az alapja; a limit felső CPU-időkvótát szab. A CPU-limit elérése throttlingot
okoz, nem feltétlenül konténerleállást. A memória limitjének túllépése OOM-killt
és újraindulást okozhat. OOM-kísérletet nem végeztem.

7. Miért fontos a CPU request a HPA-nak?
A HPA CPU utilization = tényleges CPU / CPU request × 100% értékkel dolgozik.
100m request és 50% cél esetén 50m/pod a célfogyasztás. A CPU-limit nem nevező.
Nagy terhelésnél a backend számol, ezért annak kell a legtöbb CPU-t használnia.

Mérési eredmények: README.md, 10. szakasz és docs/screenshots/.
