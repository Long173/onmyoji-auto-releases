# Ghi chú kỹ thuật

Những chỗ đã trả giá để tìm ra. Đọc trước khi "sửa lại cho gọn".

---

Những chỗ đã trả giá để tìm ra — đừng "sửa lại cho gọn":

**`cv2.imread` chết với đường dẫn Unicode.** Thư mục project tên `陰陽師Onmyoji`.
Trên Windows `imread` trả về `None` (không báo lỗi) với đường dẫn không phải
ASCII, biến "không đọc được ảnh" thành "không tìm thấy template" ở mọi khung
hình. `GameControl._read_image` đọc bytes bằng Python rồi đưa qua `cv2.imdecode`.

**Chụp màn hình dùng `PrintWindow(PW_RENDERFULLCONTENT)`**, không phải `BitBlt`.
`BitBlt` trả về ảnh cũ trên bề mặt DirectX. Click gửi bằng
`PostMessage(WM_LBUTTON*)` nên chuột thật không di chuyển và cửa sổ không cần
focus.

**Thu nhỏ game thì tool "đỗ" nó ra ngoài màn hình** (`auto/parking.py`). Cửa sổ
thu nhỏ không có vùng client: game ngừng vẽ, chụp lỗi, tác vụ đứng chờ. Người
dùng chỉ bấm dấu trừ trên chính cửa sổ game, nên trong vòng 250 ms tool mở lại
cửa sổ đó **ngay sát mép trái màn hình ngoài cùng bên trái**. Đo ngày
06/12/2026: ở ngoài màn hình (hoặc trong suốt hoàn toàn) game vẫn vẽ,
PrintWindow vẫn ra khung hình động đủ 1122×633. Những điều đã đo và không được
đổi:

- `SetWindowPlacement` mở lại cửa sổ thu nhỏ **mà không cướp focus**;
  `ShowWindow(SW_RESTORE/SW_SHOWNOACTIVATE)` thì có cướp.
- Windows kéo vị trí trong placement về một màn hình, nên phải mở ở chỗ cũ rồi
  mới `SetWindowPos` ra ngoài. Trong lúc đó cửa sổ được làm trong suốt
  (`WS_EX_LAYERED`, alpha 0) để không loé lên; cả bước mất khoảng 100 ms.
- **Chừa đúng 1 px trên màn hình** (`PARK_OVERLAP`). Pixel đó thuộc viền resize
  vô hình của khung cửa sổ (7 px ở 100%) nên không thấy gì. Đỗ hẳn ra ngoài mọi
  màn hình thì taskbar **bỏ qua** cú bấm đầu vào nút game: bản ghi WinEvent
  06/12/2026 cho thấy taskbar nhận focus còn game không nhận được gì, phải bấm
  lần hai. Chạm mép màn hình thì cú bấm đầu có tác dụng ngay.
- Đỗ ra ngoài chứ không để trong suốt tại chỗ: cửa sổ trong suốt vẫn chặn click
  vào thứ bên dưới, và chuột lướt qua vẫn làm tool dừng chờ.

Lấy lại: bấm nút game trên taskbar. Hai điều cú bấm đó có thể làm, đều đã gặp:

- đưa lên trước **popup con của game** (`Win32Window0title`, ô 30×30 trên thanh
  tiêu đề), không phải cửa sổ game — taskbar kích hoạt "popup active cuối cùng"
  của cửa sổ chủ. Vì vậy "game đang ở trước" được hỏi ở **chủ gốc** của cửa sổ
  foreground (`parking.foreground_window`), không hỏi riêng cửa sổ foreground.
  Bản đầu chỉ so cửa sổ foreground với cửa sổ game nên không bao giờ thấy cú
  bấm;
- **thu nhỏ** game, khi shell vẫn coi game là cửa sổ active. Game đang đỗ không
  thể bị thu nhỏ bằng cách nào khác (dấu trừ của nó ở ngoài màn hình), nên đỗ
  mà thấy thu nhỏ → mở ra ở chỗ cũ, đưa lên trước. Kiểm tra này đứng trước
  kiểm tra foreground.

Đã thử và **không** giúp: đợi hiệu ứng thu nhỏ chạy xong (0,5 giây) rồi mới đỗ;
gọi `ITaskbarList.ActivateTab` lên cửa sổ đang active sau khi đỗ.

Tác vụ xong/dừng, hoặc thoát tool → về chỗ cũ ở trạng thái thu nhỏ, đúng như
người dùng để. Danh sách đang đỗ được ghi vào `parked_windows` trong cài đặt;
tool crash thì lần mở sau đưa chúng về. Thông báo "game đang thu nhỏ nên tác vụ
đang chờ" chỉ còn dành cho cửa sổ không đỗ được (`Parking.stuck`).

**Cache khung hình.** Một vòng quét so tới 14 template; trước đây mỗi lần so là
một lần chụp. Với nhiều cửa sổ, chi phí đó nhân lên. Giờ mỗi vòng chụp một lần,
ảnh xám suy ra từ ảnh màu, và cache bị huỷ sau mỗi click hoặc mỗi lần chờ — để
không bao giờ so template với khung hình trước khi click.

**Cửa sổ game được resize theo *client*, không phải kích thước ngoài.** Toạ độ
và ảnh mẫu đều ghi ở client 1122×633. `geometry.Geometry` quy đổi toạ độ cố
định sang kích thước thật, nhưng `cv2.matchTemplate` **không** co giãn ảnh mẫu
— client lệch là độ chính xác giảm.

Chỗ này từng có hằng số `TARGET_WINDOW_SIZE = (1138, 672)` — kích thước **ngoài**
để đặt. Nó đúng trên đúng một máy, vì viền cửa sổ ở đó ăn 16px ngang và 39px
dọc, trừ ra vừa đẹp 1122×633. **Viền không phải hằng số.** Ở DPI 125% nó thành
21×50, và cùng kích thước ngoài đó chỉ còn client 1117×623.

Đọc ra được từ log của một máy hỏng thật:

```text
window=1138x673 client=1117x623 border=(10,40)
```

`16×1.25≈21`, `39×1.25≈49` — đúng dấu vân tay của DPI 125%.

Giờ `resize_game_window` đo viền của chính cửa sổ đang xử lý rồi cộng vào kích
thước client mong muốn, lặp vài vòng vì game tự chỉnh lại cửa sổ sau mình để giữ
tỉ lệ khung hình. Có test mô phỏng đúng viền của cả hai máy.

Đáng nói: lệch 10px **không** phải nguyên nhân làm hỏng Phá Kết Giới — đo riêng
thì nó chỉ làm điểm khớp tụt từ 1.00 xuống 0.902. Nguyên nhân thật ở mục dưới.

**Nói chuyện với game phải ở đúng không gian toạ độ của nó.** Xem `dpi.py`.

Game không nhận biết DPI. Ở scaling 125%, Windows ảo hoá nó: game tin khung
hình của nó là 898×507 và vẽ đúng ngần ấy, còn tiến trình nhận biết DPI hỏi
Windows thì được trả lời 1122×633 — kích thước tính bằng điểm ảnh thật. Cả hai
đều đúng; trộn vào nhau thì không. Đo trên máy dev sau khi tạm đặt màn hình về
125%:

| | luồng aware | luồng unaware |
|---|---|---|
| `section.png` | 0.913 — **khớp vào nền trống** | 0.991 |
| `start.png` | 0.362 (nút đang hiện rõ) | 0.986 |
| bấm nút Attack | không có gì xảy ra | vào trận |

`PrintWindow` trả về tấm bitmap 1122×633 với nội dung game nằm ở góc trên-trái
898×507, còn lại đen. Và Windows quy đổi toạ độ trong message chuột theo DPI
của **luồng gửi** — đây là chỗ khó thấy nhất, vì code click nhìn hoàn toàn đúng.

Khớp giả 0.91 vào vùng nền còn nguy hơn khớp trượt: bot bấm vào chỗ trống, không
gì mở ra, vòng lặp đứng im mà log vẫn báo "tìm thấy quái".

`dpi.game_space()` bọc mọi thao tác đo, chụp và bấm. Chỉ luồng nói chuyện với
game đổi chế độ, nên giao diện Qt vẫn nét. Ở 100% thì hai không gian trùng nhau
và không có gì thay đổi.

Có test khoá lại điều kiện vô hình này: click **phải** được gửi từ luồng
unaware. Không test thì rất dễ bị "dọn dẹp" mất mà chẳng có gì báo lỗi.

**Layout Qt lồng nhau phải set margin.** `QVBoxLayout()` không có tham số sẽ
nhận margin mặc định 9px mỗi cạnh, cộng dồn 18px vào mỗi trục và phá vỡ spacing
của design. Dùng `ui.primitives.vbox()` / `hbox()`.

**Bản đóng gói tách hai gốc đường dẫn.** Trong checkout, mọi thứ nằm chung một
thư mục. Khi frozen, PyInstaller giải nén tài nguyên vào một thư mục tạm
chỉ-đọc (`sys._MEIPASS`), còn log/cache/`.env` phải nằm cạnh exe. `paths.py`
tách thành `BUNDLE_ROOT` (đọc) và `DATA_ROOT` (ghi) — trong checkout hai cái
trùng nhau, nên lỗi loại này chỉ lộ ra sau khi đóng gói.

**Font là bản static tự dựng.** Cormorant Garamond và Lora chỉ có bản variable;
Qt 5 chỉ đọc được instance mặc định nên weight 600 sẽ bị giả lập đậm. Hai font
đã được `fonttools` làm phẳng ở weight 400/600. Tất cả đều đủ dấu tiếng Việt.

**Dừng worker theo cơ chế hợp tác** (`threading.Event`), thoát dưới 1 giây. Bản
1.0 inject `SystemExit` vào thread — có thể trúng giữa lời gọi GDI và rò handle.

**Trường `image` có hai cách viết.** JSON đóng gói dùng đường dẫn Flutter
(`assets/images/souls/x.webp`), Supabase dùng key của bucket (`souls/x.webp`).
`ImageResolver.local_path` thử cả hai — chỉ xử lý một dạng là mất sạch ảnh ngay
khi người dùng bấm đồng bộ.

**Hai kiểu phím tắt toàn máy, và vì sao chỉ giữ một.**

Thư viện `keyboard` — dùng cho F1/F2 trước đây — hoạt động bằng hook cấp thấp
`WH_KEYBOARD_LL`. Hook loại đó **nhận mọi phím gõ trên máy** rồi mới lọc ra cái
mình quan tâm. App chỉ cần đúng hai phím và không làm gì với phần còn lại, nhưng
*khả năng* đó vẫn nằm trong file exe, và đó đúng là hình dạng của một keylogger
— một trong những thứ máy quét cân nhắc khi chấm điểm một bản PyInstaller chưa
ký số. Nó còn sống lâu hơn cửa sổ tạo ra nó, để lại luồng nền chạy sau khi
dashboard đã đóng.

`RegisterHotKey` — dùng cho phím chụp nhanh trong `hotkeys.py` — thì ngược lại:
đăng ký **một** tổ hợp cụ thể với Windows, và Windows báo lại khi đúng tổ hợp đó
được bấm. Nó không có đường nào để biết phím khác, kể cả về nguyên tắc.

Nên F1/F2 quay về làm `QShortcut` của Qt (chỉ ăn khi cửa sổ app đang chọn), còn
phím chụp nhanh giữ nguyên tầm với toàn máy. Đổi lại: không bấm F1/F2 được khi
đang ở trong game nữa.

**Giả lập đi qua ADB, không qua cửa sổ.** Giả lập vẽ game bằng OpenGL vào một
cửa sổ con bọc trong thanh công cụ của nó; `PrintWindow` ra đen hoặc ra sai, và
nhiều giả lập bỏ qua chuột gửi bằng `PostMessage`. ADB thì giả lập nào cũng có,
nên `adb_control.AdbControl` thay đúng ba việc — chụp (`screencap`, ảnh thô, 0,19
giây cho 1600×900 trên BlueStacks; PNG mất 0,51), bấm (`input tap`), kéo
(`input swipe`) — còn so ảnh, cache khung hình và quy đổi toạ độ giữ nguyên của
`GameControl`. Độ phân giải của thiết bị đóng vai "client", nên ảnh mẫu 1122×633
dùng lại được: đo trên BlueStacks, nút Realm Raid 0,942, Exploration 0,982, thẻ
đối thủ 0,979, Refresh 0,946.

Ba chỗ phải để ý:

- **Mọi thứ trong app đánh dấu game bằng HWND**; giả lập không có cái nào có
  nghĩa. Nó được cấp một số âm cố định theo serial ADB
  (`window_scanner.emulator_key`), và các hàm hỏi Windows về HWND tự trả lời khi
  gặp số âm. Đừng đưa số đó vào `win32gui`.
- **Dò cổng phải song song.** Trên Windows, cổng localhost đóng không từ chối
  ngay mà chờ hết timeout; dò lần lượt hơn 20 cổng mất 3,7 giây, chạy song song
  còn 0,15 giây. Lần quét chạy trên luồng giao diện.
- **Ảnh thu nhỏ không chụp trên luồng giao diện.** Bảng điều khiển chụp mỗi 2
  giây; 0,19 giây mỗi lần là giật. `AdbControl.preview` trả ảnh cũ ngay và chụp
  ảnh mới ở luồng riêng.

Chữ số trên giả lập lệch một điểm ảnh: dấu "/" ở ô vé rộng 4 px thay vì 5 và chỉ
được 0,87 với mẫu PC (ngưỡng 0,9), nên có thêm `Ticket/slash_emulator.png`.

**Màn hình 16:10 (máy tính bảng).** Game lấy theo bề ngang, giữ nguyên cỡ mọi
thứ rồi chia phần cao dư ra: thứ bám mép trên đứng yên, thứ ở giữa xuống nửa
phần dư, thứ bám đáy xuống hết. Đo trên máy 2560x1600 (quy về ngang 1122 thì dư
68px): hơn ba mươi chỗ, chỗ nào cũng xuống đúng 0, 34 hoặc 68. Vì vậy toạ độ
trong `geometry.py` phải nói nó bám đâu: `bottom(...)`, `centre(...)`, để trần
là bám trên. Vùng tìm kiếm để trần thì tự nới xuống, vì chỉ là chỗ để nhìn.
Thêm toạ độ mới mà quên phần này thì ở 16:9 không thấy gì sai, lên 16:10 mới
bấm trượt; `tests/test_tall_screen.py` có ảnh thật của từng màn để kiểm.

Riêng sân Ném đậu không theo luật trên: đó là cảnh 3D, lên 16:10 máy quay lùi
ra nên thức thần chỉ còn 0,81 cỡ cũ. `parade_stage.py` vẽ lại sân như 16:9 rồi
mới đo bóng, đo diện tích, ngắm. Nhãn "Assist Up", dấu "Picked", thanh đậu vẫn
là giao diện, giữ nguyên cỡ, nên tìm trên ảnh gốc.

**Màn hình dài hơn 16:9 (điện thoại 20:9).** Cùng luật đó, xoay ngang: game
lấy theo chiều cao, giữ nguyên cỡ rồi chia phần ngang dư. Đo trên 2688x1216 (giả
lập MuMu bằng `adb shell wm size 1216x2688`; quy về cao 633 thì ngang 1399, dư
277px): tám màn, mọi chỗ dịch đúng 0, 138 hoặc 277, không chỗ nào dịch dọc. Toạ
độ nói nó bám đâu theo chiều ngang bằng `left(...)` hoặc `right(...)`; để trần là
ở giữa, vì đa số màn là một bảng giữa màn hình. Hai chiều lồng nhau được:
`right(bottom(...))`. Vùng tìm kiếm không nói bám ngang thì tự nới sang ngang;
vùng dùng để đọc điểm ảnh (ô màu, ô số vé, ô điểm) phải nói rõ, ví dụ
`middle(centre(...))`, kẻo nới ra rồi đọc sai. Toạ độ *tìm thấy* trên ảnh thì đã
ở đúng chỗ, đổi sang điểm ảnh cửa sổ bằng `Geometry.found`, không qua `point`
(sẽ bị dịch thêm lần nữa). Riêng danh sách tầng Phó bản bí mật thường lệch 0,41
chứ không phải ½; danh sách của bản đua tốc chưa chụp được (tài khoản thử chưa
có), nên điểm kéo của nó đặt ở phần danh sách mà cả ba cách bám đều phủ.
`tests/test_wide_screen.py` có ảnh thật. Sân Ném đậu trên màn dài được coi là
giữ chiều cao và hiện thêm hai bên, nên lấy phần 16:9 ở giữa; chưa thấy bằng
mắt vì lúc đo sự kiện đang đóng.

Bàn Demon Duel (đo 23/12/2026 trong trận thật, đổi cỡ màn MuMu giữa vòng Prep) theo
cả hai luật: nút, túi xu, bài trên tay, cửa hàng, bảng thông tin bám mép như trên, còn
bàn cờ là cảnh 3D lấp đầy chiều cao, nên lên 16:10 mọi thứ trên bàn **to ra** 1,107 lần
quanh giữa màn và mất hai bên. Vòng parade trong trận lại là máy quay khác: ở 16:10 còn 0,94
cỡ cũ và thấp xuống (`View.bridge`). `demon_duel_view.py` cắt khung hình thành từng phần
đúng chỗ như ở 16:9, nên bộ đọc không cần biết màn hình gì. Ở 16:10 tên người chơi
dài có thể che đèn lồng phải, cột ấn che đèn trái: hai đèn đó cho biết là bàn thường
hay bàn boss, nên có thêm mẫu nửa trái của đèn phải và số ô trống khớp mỗi bàn.
`tests/test_demon_duel_shapes.py` có ảnh thật.

Quái do thức thần triệu hồi chiếm một ô nhưng game không tính là quân: thả thẻ lên
đó thì bị trả về kèm "Max shikigami deployed". Bị từ chối `REFUSALS` lần thì tool
thôi thử ô đó cho tới khi ô đổi chủ.

**Số bị rơi vào giữa hai điểm ảnh.** Khung hình điện thoại thu nhỏ xuống 1122x633 nên
nét chữ nhoè khác bản PC: số "3" ở ô cấp chỉ được 0,83. Đọc hụt cấp thì tool không dám
tiêu xu, đọc hụt máu thì không biết mình sắp thua. `GlyphReader` vì vậy thử cả các bản
mẫu dịch đi một phần điểm ảnh, ở vài mức sáng, và **chỉ khi chữ rõ nét**: nới lỏng cho
mọi khung thì số 53 bị chiêu làm mờ đọc thành 3.

**Sảnh Demon Duel hiện thoáng qua giữa lúc rời trận và màn kết quả** (0,3 giây trên máy
nhanh). Nút Battle ở sảnh và nút Share ở màn kết quả nằm đúng một chỗ, nên bấm Battle lúc đó
là trúng Share. Vừa đánh xong mà chưa thấy bảng xếp hạng thì sảnh phải đứng yên
`LOBBY_SETTLE_SECONDS` giây tool mới coi là sảnh thật.

**Số Itachi tuần ở sảnh Demon Duel** in cam rồi trắng ("420/600"), phía sau có vệt vàng
trôi qua. Lúc vệt chạm số 0 cuối thì không mức sáng nào đọc được cả hai nửa: mức thấp thì
số 0 dính vệt, mức cao thì số cam vỡ nét. 73 trên 398 khung sảnh đã ghi không đọc được vì
vậy. `itachi()` lấy mỗi nửa ở mức sáng đọc được nó, thêm kênh đỏ vì ở đó số cam sáng bằng
số trắng; còn 2 khung, đều lúc chuyển cảnh. Chỉ nhận số đứng ngay sau hình vé: lúc bảng còn
trượt vào, "444" từng đọc thành 44, và "600" thành "00" thì tool đánh mãi.

Tỉ lệ cao hơn 16:10 (4:3) và dài hơn 2688x1216 chưa đo nên APK từ chối.

## Game bản Nhật

`game_client.py` phân biệt bản Nhật bằng tên gói Android của app đang ở trước
(`com.netease.onmyoji.na`), hỏi lại ở mỗi lần Start. Ảnh mẫu riêng nằm trong
`screenshots/jp/<Tác vụ>/`, cùng tên với ảnh gốc; thiếu ảnh nào thì dùng ảnh chung.
Tác vụ chưa có ảnh Nhật thì để `on_japanese=False` và Start từ chối. Cửa sổ game Nhật
trên PC và bản APK hiện vẫn bị coi là Global.

Còn thiếu ảnh Nhật: nút tự chọn đội hình, bảng thành tựu và màn chạm-bỏ-qua của Đấu
PvP; cooldown kết giới hội; lời mời Wanted Quest. Thẻ kết quả Ném đậu ghi tên theo
chiều dọc nên không đếm mảnh.

## Game bản Trung

Bản đại lục, gói `com.netease.onmyoji`, ảnh mẫu trong `screenshots/cn/`, cờ
`on_chinese`. Cách nhận bản game và dùng ảnh giống bản Nhật ở trên; mới có trên giả lập.

- **Đã chạy trong game thật (27/12/2026, MuMu 1600x900):** Thám hiểm chương, Phá Kết
  Giới (cả bảng hội), Ném đậu. Event dùng ảnh do người dùng tự cắt nên không cần gì thêm.
- **Số vé kết giới** to như bản Nhật nên chữ số hàng chục dính vào hình vé, đọc bằng
  cùng một cách.
- **Số lượt kết giới hội** in nét mảnh: số 0 chỉ được 0,65 với mẫu chung, số 6 tới 0,57,
  nên có mẫu riêng `guildZero.png` (1,00, các số khác cao nhất 0,44).
- **Bảng hỏi rời trận và bảng hỏi làm mới dùng chung một nút 确定.** Thiếu ảnh câu hỏi
  `leaveBattle.png` thì tool bấm 确定 và bỏ trận, nên đừng xoá ảnh đó.
- **Danh sách chương** ghi số Hán. Mẫu chương 1–10 cắt từ game; 11–28 ghép từ từng chữ
  vì acc chưa mở tới, chưa đối chiếu với màn hình thật.
- **Ném đậu:** thẻ kết quả ghi tên theo chiều dọc như bản Nhật nên không đếm mảnh. Nhãn
  "thêm đậu" chưa gặp nên chưa có ảnh; con mang nhãn đó bị bỏ qua. Đóng bảng kết quả
  thì game đứng ngoài phố chứ không về màn hình vào cửa, nên tool tự bấm lại lồng đèn.
  Lúc bị làm chậm, tool không biết (chữ báo dùng ảnh Global, bản Nhật cũng vậy) nên ném
  đón đầu hơi xa.
- **Demon Duel (28/12/2026):** đánh trọn trận trong game thật. Dấu "Suggested" là ô cam
  chữ **荐**: 1,00 trên thẻ có dấu, thẻ khác cao nhất 0,48. Cấp viết bằng chữ (一阶, 二阶…) nên
  mỗi cấp một ảnh trong `cn/DemonDuel/level/`; mới có tới cấp 8, cấp chưa có ảnh thì tool
  không mua EXP. Giá thẻ
  trên giả lập dính vào hình đồng xu, phải thử vài ngưỡng sáng mới đọc được. Chưa gặp
  màn hộp huy hiệu, chọn huy hiệu và báo đầy tay nên thiếu `emblemUse`, `foundChoice`,
  `handFull`.
- **Địa vực (29/12/2026):** bố cục như bản Global, chỉ chữ 挑战 trên bảng boss nằm cao hơn nên
  `CHALLENGE_REGION` nới lên trên. Mẫu `scoreZero` chỉ cắt số 0 và khoảng trống hai bên:
  kèm chữ 评分 thì bảng 100 điểm vẫn được 0,89, tool sẽ đánh mãi một con; cắt lại còn 0,61.
  Lần đầu vào mỗi boss có bảng nhắc luật che màn chuẩn bị, bấm 准备 xuyên qua là tắt.
  Acc mới chỉ mở một boss và một lượt mỗi ngày (lượt hai cần 2000 danh vọng). **Chưa có ảnh
  nút đổi độ khó (极)**: nếu nút nằm đúng chỗ như bản Global thì tool
  dừng, báo không đọc được độ khó; nằm chỗ khác thì tool tưởng acc chỉ có Normal. Chưa kiểm.
- **Phụ bản ngự hồn, Đấu PvP** có vài ảnh nhưng chưa bật. Ngự hồn thiếu nút bắt đầu lúc
  sáng (cần người chơi cùng). Đấu PvP thiếu trống 战, nút 手动, nút tự chọn đội hình,
  bảng thành tựu và màn chạm-bỏ-qua; điểm số chỉ có một khung bị làm tối, đọc được ở
  ngưỡng sáng 90–95, nên phải đo lại trên sảnh lúc sáng.
- **Chưa thấy màn hình nào:** lời mời Wanted Quest, câu báo cooldown kết giới hội
  (nút Attack màu xám thì đã nhận được), Bondling,
  Secret Zone loại 10 tầng.

## Giới hạn

- Năm tác vụ đang chạy được: Phá Kết Giới, Ném đậu, Thám hiểm chương, Phụ bản
  ngự hồn, Event. Các chế độ khác chưa có.
- Chỉ chạy trên Windows (`pywin32`, PrintWindow, PostMessage).
- Wiki cần checkout `onmyoji_wiki` nằm cạnh thư mục dự án để có dữ liệu và ảnh
  offline; không có thì phải đồng bộ từ Supabase.
- F1/F2 chỉ hoạt động khi cửa sổ app đang được chọn. Phím chụp nhanh
  (`Ctrl+Shift+S`) thì toàn máy, nhưng Windows có thể từ chối nếu tổ hợp đó đã
  có ứng dụng khác giữ — app báo lại chứ không im lặng.

---

[← Về trang chính](../README.md)
