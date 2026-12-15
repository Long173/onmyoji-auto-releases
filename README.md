# Onmyoji Tool

[![Test](https://github.com/Long173/onmyoji-auto-releases/actions/workflows/test.yml/badge.svg)](https://github.com/Long173/onmyoji-auto-releases/actions/workflows/test.yml)

**Auto miễn phí cho Onmyoji PC. Game tự cày, bạn cứ làm việc của bạn.**

🌐 **[Trang giới thiệu + video hướng dẫn](https://long173.github.io/onmyoji-auto-releases/)** · ⬇️ **[Tải bản mới nhất](https://github.com/Long173/onmyoji-auto-releases/releases/latest)**

## Tool làm được gì

| Tác vụ | Tool tự làm |
| --- | --- |
| **Phá Kết Giới** | Phá kết giới theo target đã chọn, hết vé thì dừng |
| **Ném đậu** | Vào Demon Parade, rải đậu cả vòng, hết vé thì dừng |
| **Thám hiểm chương** | Đánh quái, thấy boss thì đánh boss, xong vào lại chương |
| **Phụ bản ngự hồn** | Chạy phòng co-op, tự bấm Bắt đầu và qua màn kết thúc |
| **Đấu PvP** | Tự vào trận, auto đánh tới khi đạt điểm mục tiêu |
| **Event** | Tự bấm lặp lại để đánh event |

- **Chạy nền:** không chiếm chuột, không cần để game ở trước, thu nhỏ vẫn chạy.
- **Nhiều cửa sổ cùng lúc:** mỗi cửa sổ game một việc.
- **Tự trả lời lời mời Truy nã** (chấp nhận hoặc từ chối) để auto không bị kẹt.
- **Steam và giả lập:** BlueStacks, MuMu, LDPlayer, Nox, MEmu.

## Dùng thế nào

1. Tải file `.zip` ở [Releases](https://github.com/Long173/onmyoji-auto-releases/releases/latest), giải nén.
2. Chạy `Onmyoji Tool.exe` **ngay trong thư mục đó**. Không cần cài gì.
3. Mở game, bấm **Quét cửa sổ**, chọn tác vụ, bấm **Bắt đầu**.

`F1` tạm dừng tất cả · `F2` dừng tất cả · có bản mới tool tự báo.

**Giả lập:** bật ADB trong cài đặt giả lập (BlueStacks: Cài đặt → Nâng cao), để màn hình 16:9 rồi quét như thường.

## Windows / diệt virus cảnh báo?

- **"Windows protected your PC"**: bấm **More info**, rồi **Run anyway**. File chưa có chữ ký số nên mới bị cảnh báo.
- **Diệt virus báo nhầm**: tool tự bấm và chụp cửa sổ game, giống hành vi mà máy quét hay nghi ngờ. Mã nguồn công khai ngay trong repo này. Muốn kiểm tra file thì so mã SHA-256 với file `latest-v2.json` của release:

```powershell
Get-FileHash .\OnmyojiTool-<phiên bản>.zip -Algorithm SHA256
```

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
python tools/build_site.py     # dựng trang giới thiệu vào build/site/
```

Log nằm ở `logs/onmyoji_auto.log`.

Tài liệu trong `docs/`:

- [Kiến trúc](docs/kien-truc.md): thêm tác vụ mới chỉ cần khai một `TaskSpec` trong `src/tasks.py`.
- [Các tác vụ auto](docs/tac-vu.md): từng vòng lặp chạy thế nào.
- [Đóng gói và phát hành](docs/dong-goi-va-phat-hanh.md): build .exe, tự cập nhật, trang GitHub Pages.
- [Ghi chú kỹ thuật](docs/ghi-chu-ky-thuat.md): DPI, chụp màn hình, toạ độ. Nên đọc trước khi sửa.

</details>
