# Hunyuan3D çizgi film büstü → assets/avatar.glb

Şu anki avatar: çizgi film referans çiziminden Hunyuan3D-2.1 ile üretilmiş büst (baş, saç, omuzlar) +
MakeHuman gövdesi/kolları/iskeleti (`tools/avatar/build_avatar.py`). Gerçek fotoğraf kullanılmadı.

## Adımlar

1. **Şekil**: referans çizim Hunyuan3D-2.1'in Hugging Face demosuna (`tencent/Hunyuan3D-2.1`, `/shape_generation`)
   verildi → `shape_raw.glb` (git dışı, 15 MB). Doku üretimi ücretsiz GPU süresini aştığı için yapılmadı.
2. **Hazırlık + renk** (Blender, MCP for Blender eklentisi üzerinden çalıştırıldı; başsız `blender -b` ile de çalışır):
   - `prep_mesh.py`: dönüşümleri uygular, ~90k yüze indirir, önden ortografik render alır (`ortho.json`).
   - `project_colors.py`: referans çizim MediaPipe yüz noktalarıyla render'a hizalanır (`ref2render.npy`), görünür ön
     yüzeylere renk yansıtılır (ışın testiyle örtülme kontrolü); gizli yüzeyler bölge etiketiyle (saç/ten/üst) boyanır.
     Sonuç: `bust_colored.glb` (COLOR_0).
3. **Yüz düzeneği**: `blender -b -P tools/avatar/hunyuan/face_rig.py` → `bust_face.glb` (git dışı, yeniden üretilir)
   + `face_rig.json`. Göz açıklıkları kesilip göz küreleri (`eye_tex.png`) eklenir; dudak yarığı, ağız içi, diş, dil;
   52 şekil anahtarı (ARKit alt kümesi + 15 `viseme_*`). Doğrulama render'ları: `face_rig_render.py`.
4. **Montaj**: `tools/avatar/hunyuan/build_hy.sh --bust tools/avatar/hunyuan/bust_face.glb --face-json tools/avatar/hunyuan/face_rig.json`
   → `mount.py` büstü MH omuzlarına hizalar, kapanan MH yüzlerini siler, kol kütüklerini keser/yumuşatır, Neck/Head ve
   LeftEye/RightEye kemiklerini yerleştirir, ağırlık verir (büst yalnızca omurga/boyun/baş/omuz; kol ağırlığı yalnızca
   dikiş bandında), eksik ARKit adlarına boş anahtar ekler → `fix_skeleton.py` → gltf-transform → `assets/avatar.glb`.

## Lisans

Büst şekli Tencent Hunyuan3D-2.1 ile üretildi (Tencent Hunyuan 3D 2.1 Community License; kullanım koşullarına bakın).
Gövde/kollar MakeHuman CC0. Renkler, sahibinin kendi çizgi film çiziminden yansıtıldı.

## Bilinen kusurlar

Saçın sol üstünde arka plandan gelen morumsu leke, sol omuz kenarında pürüz, göz çevresinde eski boya izleri,
göz bakışı hareketi zayıf.
