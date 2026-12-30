# Onmyoji Tool — Onmyoji auto miễn phí cho PC (Windows)

[![Test](https://github.com/Long173/onmyoji-auto-releases/actions/workflows/test.yml/badge.svg)](https://github.com/Long173/onmyoji-auto-releases/actions/workflows/test.yml)

**Onmyoji Tool** là tool auto Onmyoji (Âm Dương Sư) miễn phí, mã nguồn công khai, chạy trên Windows 10/11 với game bản Steam lẫn giả lập, có bản APK cho điện thoại, máy tính bảng Android.

🌐 **[Trang giới thiệu + video hướng dẫn](https://onmyojitool.id.vn/)** · ⬇️ **[Tải bản Windows](https://github.com/Long173/onmyoji-auto-releases/releases/latest)** · 📱 **[Tải APK](#bản-android-apk)** · 🇬🇧 **[English](#english)**

## Tính năng

| Tác vụ | Tool tự làm | Global | Nhật | Trung |
| --- | --- | :---: | :---: | :---: |
| **[Phá Kết Giới](https://onmyojitool.id.vn/tac-vu/pha-ket-gioi.html)** | Phá kết giới theo target đã chọn, hết vé thì dừng | ✅ | ✅ | ✅ |
| **[Ném đậu](https://onmyojitool.id.vn/tac-vu/nem-dau.html)** | Ném đậu Demon Parade, ưu tiên SSR/SP và boss | ✅ | ✅ | ✅ |
| **[Thám hiểm chương](https://onmyojitool.id.vn/tac-vu/tham-hiem.html)** | Đánh quái và boss, xong vào lại chương | ✅ | ✅ | ✅ |
| **[Phụ bản ngự hồn](https://onmyojitool.id.vn/tac-vu/ngu-hon.html)** | Chạy phòng co-op, tự bắt đầu và qua màn kết thúc | ✅ | ✅ |  |
| **[Đấu PvP](https://onmyojitool.id.vn/tac-vu/dau-pvp.html)** | Tự vào trận tới khi đạt điểm mục tiêu | ✅ | ✅ |  |
| **[Địa vực](https://onmyojitool.id.vn/tac-vu/dia-vuc.html)** | Đánh 3 Area Boss trong mục Add | ✅ |  | ✅ |
| **[Khế linh](https://onmyojitool.id.vn/tac-vu/bat-khe-linh.html)** | Search đủ số con đã chọn rồi bắt hết | ✅ |  |  |
| **[Phó bản bí mật](https://onmyojitool.id.vn/tac-vu/pho-ban-bi-mat.html)** | Đánh 10 tầng Secret Zone của tuần | ✅ |  |  |
| **[Demon Duel](https://onmyojitool.id.vn/tac-vu/demon-duel.html)** | Đánh cờ tới khi đủ Itachi tuần | ✅ |  | ✅ |
| **[Event](https://onmyojitool.id.vn/tac-vu/event.html)** | Bấm lặp lại để đánh event | ✅ | ✅ | ✅ |

Bản Nhật và Trung đang thử nghiệm, chỉ chạy trên giả lập, tool tự nhận ra. Phụ bản ngự hồn và Event của bản Nhật chưa thử trong game thật. Gặp lỗi thì báo mình qua [Facebook](https://www.facebook.com/tony17399), kèm ảnh chụp màn hình càng tốt.

- **Chạy nền:** không chiếm chuột, thu nhỏ game vẫn chạy, mỗi cửa sổ game một việc.
- **Tự trả lời lời mời Truy nã** để auto không bị kẹt.
- **Steam và giả lập:** BlueStacks, MuMu, LDPlayer, Nox, MEmu.

## Tải và dùng thế nào

1. Tải file `.zip` ở [Releases](https://github.com/Long173/onmyoji-auto-releases/releases/latest), giải nén.
2. Chạy `Onmyoji Tool.exe` **ngay trong thư mục đó**. Không cần cài gì.
3. Mở game, bấm **Quét cửa sổ**, chọn tác vụ, bấm **Bắt đầu**.

`F1` tạm dừng tất cả · `F2` dừng tất cả · có bản mới tool tự báo.

**Giả lập** phải bật ADB và để màn hình 16:9:

- BlueStacks: Cài đặt → Nâng cao → Android Debug Bridge.
- LDPlayer: Cài đặt → Cài đặt khác → ADB debugging → Open local connection, rồi khởi động lại.

## Bản Android (APK)

Dành cho điện thoại, máy tính bảng. Đủ 10 tác vụ, điều khiển bằng bong bóng nổi trên game.

1. Tải **[OnmyojiTool-Android-3.56.apk](https://github.com/Long173/onmyoji-auto-releases/releases/download/android-3.56/OnmyojiTool-Android-3.56.apk)** trên máy Android, chạm vào file để cài.
2. Mở Onmyoji Tool, bật quyền **Trợ năng**.
3. Vào game, chạm bong bóng, chọn tác vụ, bấm **Bắt đầu**. Giữ bong bóng để dừng.

▶️ [Video hướng dẫn bản Android](https://youtu.be/MTDG7uz8thA)

Cần Android 11 trở lên, màn hình ngang 16:9, 16:10 hoặc dài tới 20:9. Có bản mới thì cài đè lên, cài đặt cũ vẫn giữ.

**Bị Google Play Protect chặn cài?** Chọn 1 trong 2 cách:

- **Cài từ máy tính (adb):** bật Gỡ lỗi USB trên máy, cắm cáp, rồi chạy `adb install OnmyojiTool-Android-3.56.apk` ([tải adb](https://developer.android.com/tools/releases/platform-tools)).
- **Tạm tắt Play Protect:** CH Play → ảnh đại diện → Play Protect → cài đặt → tắt quét ứng dụng. Cài xong **bật lại ngay**.

Chỉ dùng file APK tải từ trang GitHub này.

## Windows / diệt virus cảnh báo?

- **"Windows protected your PC"**: bấm **More info**, rồi **Run anyway**. File chưa có chữ ký số nên mới bị cảnh báo.
- **Diệt virus báo nhầm**: tool tự bấm và chụp cửa sổ game nên hay bị nghi ngờ. Muốn kiểm tra file thì so mã SHA-256 với file `latest-v2.json` của release:

```powershell
Get-FileHash .\OnmyojiTool-<phiên bản>.zip -Algorithm SHA256
```

## English

**Onmyoji Tool** is a free, open-source auto tool for Onmyoji on Windows 10/11 (Steam and Android emulators), with an APK for Android phones and tablets. It runs in the background on many game windows at once and never takes your mouse.

🌐 **[English website + video guides](https://onmyojitool.id.vn/en/)** · ⬇️ **[Download for Windows](https://github.com/Long173/onmyoji-auto-releases/releases/latest)** · 📱 **[Download the APK](#bản-android-apk)**

The [table above](#tính-năng) shows which tasks work on the Global, Japanese (Nhật) and Chinese (Trung) games, in this order: Realm Raid, Demon Parade, Exploration, Souls, Duel, Area Boss, Bondling, Secret Zone, Demon Duel, Event. The Japanese and Chinese games are experimental and run on emulators only. Something broken? Tell me on [Facebook](https://www.facebook.com/tony17399).

## Giấy phép

**Tool miễn phí. Nếu bạn phải trả tiền cho ai để có nó thì bạn đã bị lừa.**
Dùng và chia sẻ thoải mái, nhưng không được bán, không cho thuê, không gói kèm dịch vụ thu phí ([PolyForm Noncommercial 1.0.0](LICENSE)).

Thấy hay thì cho mình 1 ⭐ nha.

---

<details>
<summary><b>Dành cho người muốn build hoặc sửa tool</b></summary>

Cần Python 3.10+ trên Windows.

```bash
pip install -r requirements.txt
python src/app.py              # thêm -v để ghi log từng cú click
python -m pytest tests -q      # không cần game, không cần mạng
pip install fonttools brotli   # chỉ cần khi dựng trang giới thiệu
python tools/build_site.py     # dựng trang giới thiệu vào build/site/
```

Log nằm ở `logs/onmyoji_auto.log`.

Tài liệu trong `docs/`:

- [Kiến trúc](docs/kien-truc.md): thêm tác vụ mới chỉ cần khai một `TaskSpec` trong `src/tasks.py`.
- [Các tác vụ auto](docs/tac-vu.md): từng vòng lặp chạy thế nào.
- [Đóng gói và phát hành](docs/dong-goi-va-phat-hanh.md): build .exe, tự cập nhật, trang GitHub Pages.
- [Ghi chú kỹ thuật](docs/ghi-chu-ky-thuat.md): DPI, chụp màn hình, toạ độ. Nên đọc trước khi sửa.

</details>
