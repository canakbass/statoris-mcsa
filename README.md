# Statoris

Asenkron motor arızalarını, motora dokunmadan, elektrik panosundan ölçülen akım ve gerilimle bulmaya çalışan kestirimci bakım prototipi.

**Durum: Aralık 2026'da yazılım prototipi aşamasında (TRL 3) durduruldu.** Donanım yapılmadı, sahada denenmedi.

![Demo: simülatörde kırık rotor çubuğu verilen pompada kritik uyarı, kanıtı ve önerilen eylem](docs/img/demo.png)

_Yerel demo. Ekrandaki motorlar simülasyondur._

## Ne yapıyor

Bir arıza skoru vermekle kalmıyor, sorunun nereden geldiğini de söylüyor:

| Kaynak | Örnek | Önerilen ilk adım |
|---|---|---|
| Şebeke / pano | Gerilim dengesizliği, gevşek bağlantı | Motoru sökme, panoyu kontrol et |
| Proses / yük | Tıkanma, kuru çalışma, kavitasyon | Pompa hattını ve vanaları kontrol et |
| Motor içi | Kırık rotor çubuğu, sargı kısa devresi | Yedek motoru hazırla, değişim planla |
| Mekanik | Sürtünme, eksen kaçıklığı, rulman | Yağlama, kaplin ve rulman kontrolü |

Kanıt yetmediğinde tek bir kaynak seçmiyor, "ayırt edilemedi" deyip olasılıkları gösteriyor.

Sinyal yolu: 3 faz akım ve gerilim → 36 öznitelik (simetrik bileşenler, sanal tork, spektral yan bantlar) → motorun o yükteki normaliyle karşılaştırma → fizik kurallarıyla kaynak kararı. Öznitelik hesabı hem Python'da hem mikrodenetleyici için saf C99'da yazıldı.

## Sonuçlar

**Çalışanlar**

| Ölçüm | Sonuç | Veri |
|---|---|---|
| Python ile C motorunun eşdeğerliği | 162 / 162 pencere | Simülasyon ve 7 açık veri seti |
| Elektriksel güçten hesaplanan tork, yük sürücüsünün kestirimine karşı | r = 0,999 | Açık veri, 898 pencere |
| Kırık rotor çubuğu izi | 4 yükün 4'ünde çubuk sayısıyla artıyor | Açık veri, 20 kayıt |
| Kaynak kararı | 432 arızalı pencerede 334 doğru, 64 "ayırt edilemedi", 1 yanlış, 33 kaçan | **Yalnız simülasyon** |

**Çalışmayanlar**

- Rulman arızası akımdan ayırt edilemedi (AUROC 0,46; veri seti sürücülü senkron motordu).
- Alarm eşiği, üç açık veri setinin yeni sağlam kayıtlarında %16–29 yanlış alarm verdi.
- Alan uyarlamasının (CORAL) yeni motora geçişte işe yaradığı gösterilemedi.
- C motoru yaklaşık 266 KB çalışma alanı ve pencerenin tamamını ister. Mikrodenetleyicide hiç ölçülmedi.

Ölçüm yöntemleri, güven aralıkları ve hangi sonucun neden kanıt sayılmadığı: [docs/RESULTS.md](docs/RESULTS.md).

## Çalıştırma

Gerekenler: Python 3.13, `uv`, `gcc`, `make`. Kurulumdan sonra internet gerekmez.

```bash
git clone https://github.com/canakbass/statoris-mcsa.git && cd statoris-mcsa
uv venv --python 3.13 .venv && uv pip install -r requirements.txt
./run_demo.sh                 # http://127.0.0.1:8000
.venv/bin/python -m pytest
```

Açık veri setleri depoda değildir. Kaynakları [veri kataloğunda](data/DATASET_CATALOG.md); onlara ihtiyaç duyan testler, veri yoksa atlanır. `scripts/run_benchmarks.py` bu durumda ölçümleri yalnız ekrana yazar, `docs/RESULTS.md` dosyasını değiştirmez.

## Nerede ne var

| Klasör | İçerik |
|---|---|
| `sim_hil/` | 3 fazlı asenkron motor ve arıza simülatörü |
| `dsp_ml/` | Öznitelik motoru (Python referansı), veri şeması, TinyML |
| `firmware/` | Aynı öznitelik motoru ve TinyML çıkarımı, saf C99 |
| `edge_server/`, `dashboard/` | Karar kuralları, yerel sunucu ve arayüz |
| `scripts/`, `kaggle/` | Veri denetimi, değerlendirme ve ölçüm betikleri |
| `docs/` | [Mimari](docs/ARCHITECTURE.md), [kararlar](docs/DECISIONS.md), [sonuçlar](docs/RESULTS.md), [demo akışı](docs/DEMO_GUIDE_TR.md) |
| `marka/` | Logo |

## Neden durduk

Statoris'i bir ürüne dönüştürmeyi değerlendirdik ve devam etmemeye karar verdik. Yerleşik rakiplerin olduğu bir pazarda ürünü sahaya çıkarmak yıllar sürecek tam zamanlı bir emek istiyordu; beklediğimiz karşılık buna değmiyordu. Teknik tarafta da rulman tespiti ve yanlış alarm oranı gerçek motorlarla uzun bir çalışma gerektiriyordu.

Yazılım, tekrar kullanılabilecek bir mühendislik çalışması olarak burada duruyor.

## Lisans

Kod [MIT lisansı](LICENSE) ile paylaşılıyor. Açık veri setleri kendi lisanslarına tabidir ve bu depoda yer almaz. Kaggle değerlendirmesinin ham çıktıları da depoda değildir; özetleri `docs/RESULTS.md` dosyasındadır.
