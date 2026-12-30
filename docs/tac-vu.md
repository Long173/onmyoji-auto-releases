# Các tác vụ auto

Từng vòng lặp hoạt động ra sao, và những chỗ đã trả giá để tìm ra cách nhận
biết đúng màn hình.

---

## Vòng lặp Phá Kết Giới

Mỗi vòng chụp **một** khung hình rồi đi qua chuỗi handler theo thứ tự ưu tiên;
handler nào khớp template trước thì xử lý và kết thúc vòng đó.

```
chụp khung hình (PrintWindow)
        │
        ├─ hết vé?            -> bật "hết vé thì đánh hội": sang tab Guild
        │                        còn lại (hoặc hết cả lượt hội): dừng, báo xong
        ├─ có lời mời truy?   -> bấm Từ chối (hoặc Chấp nhận)
        ├─ popup cooldown?    -> đóng popup, tìm mục tiêu khác
        ├─ nhận thưởng?       -> click 2 lần, +1 trận
        ├─ sẵn sàng?          -> xác nhận, rồi click slot đã chọn
        ├─ đang đánh?         -> chờ 5s
        ├─ nút START xám?     -> không bấm: đóng thẻ, chờ cooldown
        ├─ nút START sáng?    -> click, chờ trận vào
        ├─ chưa vào PKG?      -> mở màn hình PKG
        ├─ thấy địch?         -> click địch, rồi click Tấn công
        ├─ ếch?               -> click, rồi click Tấn công
        ├─ kết thúc trận?     -> click
        ├─ thua?              -> click, đánh dấu cần refresh
        ├─ màn xếp hạng?      -> refresh danh sách
        └─ hộp thoại OK?      -> đóng
```

Nếu cùng một màn hình (START hoặc danh sách địch) khớp liên tiếp
`STUCK_LIMIT = 10` khung hình, bot coi như có modal vô hình đang nuốt click và
bấm vào góc trái-trên để đóng nó.

Trên bảng Guild, nút Tấn công **xám** nghĩa là cooldown chưa hết; bấm vào chỉ
ra popup "Cooldown time is not yet up!". Bot đo độ bão hoà màu của nút (xám ~25,
sáng ~150, ngưỡng `ATTACK_GREY_SATURATION = 80`) và không bấm nút xám mà đóng
thẻ, chờ 5s rồi xem lại. Xám liền hơn 10 phút thì bấm thử một lần cho game tự
trả lời, phòng khi đọc nhầm màu.

"Hết vé thì phá kết giới hội": khi bảng cá nhân được xác nhận hết vé (game báo
không đủ vé, hoặc 3 lần bấm thử không vào trận) bot bấm tab Guild
(`geometry.GUILD_TAB_POINT`) thay vì dừng. Danh sách thẻ đã gạch và lệnh refresh
đang chờ đều bỏ, vì chúng thuộc bảng cũ. Bấm `GUILD_SWITCH_ATTEMPTS = 3` lần mà
bảng vẫn là bảng cá nhân (chưa vào hội) thì dừng như thường. Hết lượt hội thì
dừng theo "Tự dừng khi hết vé".

Thẻ đã đóng dấu **KO** không khớp mẫu thẻ địch nên bị bỏ qua ngay, không tốn lần
bấm nào.

Nút **sáng** bấm mà không vào trận nghĩa là kết giới vừa bị người khác phá, bảng
chưa kịp đóng dấu KO: bấm **một** lần, chờ `ATTACK_HANDOVER_SECONDS = 3` giây mà
bảng vẫn còn thì bot gạch thẻ đó và chuyển mục tiêu khác. Trận thật vào sau
khoảng 1 giây (đo 5 trận trong bản quay), và trong log khoảng 4.300 trận nhiều
nhất 2 trận phải bấm lại sau khi chờ hết giờ. Trước khi gạch, bot nhìn lại một
lần: nút đã biến mất thì là trận chỉ tải chậm, không gạch. Có hộp thoại vừa đè
lên bảng thì cú bấm đó không tính.

Hàng thẻ cuối bảng hội không đủ chỗ mở bảng xuống dưới nên game mở **lên trên**
(`ATTACK_BUTTON_OFFSET_ABOVE`); tính theo độ lệch thường thì nút đó bị nhận nhầm
là của hàng 2.

## Đấu PvP: chỉ bấm công tắc đang **tắt**

Dựng từ bản quay 18 trận xếp hạng (`recordings/pvp`, Tier 1 → Tier 5). Một trận
khoảng một phút, luôn đi qua cùng các màn:

```
sảnh ── Battle ──> ghép trận (~15s) ──> chọn thức thần ──> trận ──> kết quả ──> sảnh
                                                                  │
                                       lên bậc / thành tựu  <─────┘ (thỉnh thoảng)
```

Có hai kiểu màn chọn thức thần, và ở Tier 5 cả hai xen kẽ nhau:

- **Chọn cùng lúc** (chữ "Fight", đếm 30 giây): game tự đặt đội đã lưu, chỉ cần
  bấm **Ready**.
- **Chọn theo lượt** (trống "Round 1…4"): mới vào thì auto pick luôn **tắt**, nút
  ghi "Auto Deploy". Bấm một lần thì nó thành "Cancel Auto" và game tự chọn hết.

Mỗi nút tác vụ bấm đều là một **công tắc mà chữ trên nó cho biết trạng thái**, và
tác vụ chỉ bấm khi nó đang tắt — bấm nhầm lúc đang bật là tắt mất cái vừa bật:

| Nút | Đang tắt | Đang bật | Tách được bao xa (ảnh xám) |
|---|---|---|---|
| Ready | chữ đỏ | chữ xám, có dùi trống | 0,95 / tối đa 0,84 — ngưỡng 0,9 |
| Auto Deploy | "Auto Deploy" | "Cancel Auto" | 0,99 / 0,57 |
| Auto trong trận | "Manual" | "Auto" | 0,85 / 0,59 |

Chữ đổi chậm hơn cú bấm một chút (Ready mờ dần từ đỏ sang xám hơn một giây), nên
mỗi nút bị chặn bấm lại trong 3 giây — Ready là 5 giây. Trận nào cũng bắt đầu ở
Manual; trong bản quay người chơi bấm sang Auto bằng tay gần như mọi trận.

Kết quả, lên bậc và bảng **"Achievement Complete"** được chạm qua ở cùng một chỗ
(giữa đáy màn hình). Phần thưởng 1/3/5 trận thắng đầu tuần đến qua chính bảng
thành tựu đó (ở trận thắng thứ 1, 3, 5 trong bản quay); "Wins This" thì tự cộng,
không cần bấm. Thắng hay thua đều ra cùng chữ "Tap to continue", nên tác vụ
không cần biết.

Chữ đó **nhấp nháy tới gần như mất hẳn**: có người gửi ảnh tác vụ đứng ở màn
Defeat, lúc đó chữ chỉ khớp 0,41 (ngưỡng 0,85). Nên tác vụ nhìn thêm biểu tượng
chia sẻ nhỏ dưới đội hình, cái này không nhấp nháy: 0,76 trở lên trên mọi màn kết
quả của bản quay, chỗ khác cao nhất 0,60.

Màn **"Best of All"** (thức thần hay nhất trận) hiện **trước** màn Victory và không
có chữ nào, chỉ có nút **Share** lớn, nên nhận qua nút đó; chạm chỗ trống là qua (thử
thật trên MuMu 29/12/2026). Mới có mẫu nút tiếng Anh; bản Nhật và Trung chưa có ảnh.

Hai mẫu nút này phải cắt **gọn trong hình thoi của nút**. Bản 3.54 cắt dính cả nền ở
bốn góc: đo trên các ảnh có sẵn thì đẹp, nhưng gặp "Best of All" nền tuyết trắng chỉ
còn 0,57 và lại đứng. Cắt gọn thì nền màu gì cũng từ 0,94 trở lên.

Hộp quà thắng trận mở ra trên sảnh cũng ghi "Tap to continue". Chữ đó đi cùng trống
Battle thì chỉ chạm qua, không đếm thành một trận.

Bảng thành tựu và màn lên bậc vẽ **đè lên sảnh**, và trống Battle vẫn khớp xuyên
qua chúng — nên chúng phải được xét trước Battle.

### Dừng: mục tiêu điểm, hoặc hết giờ

Trước mỗi lần bấm Battle, tác vụ đọc điểm dưới bậc ở sảnh (`1958/2000`) và dừng
khi đủ mục tiêu: 2400, 2700, hoặc Danh sĩ = 3000. Hết giờ mở PvP thì trống
Battle thành **"Prac."** (luyện tập); tác vụ không bấm nó mà dừng luôn.

**Đọc điểm** dùng cách tách chữ của ô vé (`raid_tickets.py`): cột sáng trong một
dải cố định tách thành từng chữ. Ngưỡng sáng từ 100 tới 150 đều tách đúng cả 20
sảnh trong bản quay; chọn 135. Nhưng **so chữ** thì không mượn được: trượt mẫu
trên chữ đã đệm viền không phân biệt được 5, 6 và 8 — một chữ "6" của 1760 được
0,90 là 5, 0,88 là 8 và chỉ 0,84 là chính nó. Chữ ở đây rộng 7 px, khác nhau một
hai điểm ảnh ở một góc, mà trượt vài pixel là xoá mất. Nên không trượt nữa: cắt
chữ sát mực, kéo về một cỡ cố định, so từng điểm với **nhiều** mẫu mỗi chữ (một
mẫu "6" duy nhất vẫn thua "5", vì cùng một chữ rơi lên lưới điểm ảnh khác nhau
mỗi khung). Bỏ từng chữ ra khỏi tập mẫu rồi đọc lại nó: 171/171 chữ đúng, hơn
chữ kế tiếp ít nhất 0,14.

**Danh sĩ không có điểm.** Từ Danh sĩ trở lên sảnh đếm sao, "5/30" cạnh một ngôi
sao, thấp hơn dòng điểm khoảng 10 px. Quy tắc (do người chơi đưa ra): thấy số
không đủ 4 chữ số là đã lên Danh sĩ — mục tiêu cao nhất — nên tác vụ dừng. Tác vụ
đọc cả hai dòng; trên 21 sảnh thường dòng sao chưa lần nào ra một "N/M" ngắn, còn
trên sảnh Grand Celebrity (ảnh người chơi gửi) nó đọc đúng "5/30".

**Bản chụp thật khác bản quay.** Lần chạy thật đầu tiên dừng ngay ở sảnh đầu: dấu
"/" ở đó rộng 4 px, còn mọi dấu "/" trong bản quay (1136x640 thu về 1122x633) chỉ
3 px, và chỉ được 0,66. Chữ vẽ đúng ở cỡ chuẩn rộng hơn chữ bị thu nhỏ một điểm
ảnh, chữ hẹp chịu ảnh hưởng nhiều nhất. Các mẫu `*_live*` trong
`screenshots/Duel/digits` cắt từ chính lần chụp đó.

**Một ngưỡng sáng là không đủ.** Có người đặt mục tiêu 2700 mà tới 2470 tác vụ
dừng vì không đọc được sảnh, dù vài phút trước vẫn đọc được trên chính máy đó.
Vẽ lại 21 sảnh theo 38 kiểu máy khác nhau (cỡ cửa sổ khác, tối hơn, sáng hơn, hơi
nhoè, lệch nửa điểm ảnh) thì cách đọc một ngưỡng chỉ đúng 294/798, và **sai** 59:
tối đi 10% là số "1" mảnh ở đầu biến mất, 1812 thành 812. Nay mỗi dải được đọc ở 9
ngưỡng × 4 cách xử lý (nguyên bản, cân sáng, cân sáng sau khi làm nét nhẹ và mạnh)
rồi **bỏ phiếu**: dòng dài nhất thắng, vì ngưỡng sai chỉ làm rơi chữ chứ không đẻ
thêm; phải thấy ít nhất hai lần và chiếm 75% phiếu. Chữ được cắt theo hàng bằng
đúng ngưỡng đã tách cột. Kết quả: 797/798 đúng, không lần nào sai. Các bậc trên
2000 chưa từng quay được nên thử bằng số ghép từ chữ thật: 1959/1980, không sai.
Ảnh sảnh người đó gửi sau xác nhận đúng nguyên nhân: "2470/2700" mờ hẳn, mực sáng
161 thay vì 225, nên ngưỡng 135 xé mỗi chữ thành nhiều mảnh. Mỗi mẫu chữ nay có
thêm hai bản làm mềm, chỉ dùng khi dòng chữ mờ và mẫu thường không đọc được; nhờ đó
ảnh này đọc đúng 71/72 cách cắt, không lần nào sai.

Đọc không ra thì trả về *không đọc được*, không bao giờ là một con số đoán. Có
mục tiêu mà sảnh không đọc được 6 lần liền thì tác vụ **dừng** — một bảng mờ dần
qua sảnh chỉ tốn một hai lần. Thà dừng ở đó còn hơn đánh tiếp qua mục tiêu mà
không thấy nó. Lúc dừng nó lưu ảnh sảnh vào `logs/ket/` để còn biết vì sao không
đọc được. Từ Danh sĩ trở lên có cấm thức thần, tác vụ không làm thay được.

## Địa vực: nút độ khó ghi **ngược**

Dựng từ một lượt đánh tay (`recordings/area_boss`, 167 ảnh): hạ 3 boss, trong đó
có một lần thua.

```
bản đồ Thám hiểm ──> Area Boss ── Filter ──> danh sách, mục Add ──> bảng boss
                         ^                                          │   ^
                         └───────────────── X ──────────────────────┘   │ chạm
                                                Challenge → trận → kết quả
```

**Nút Difficulty ghi chế độ sẽ chuyển sang, không phải chế độ đang chọn.** Bấm
tới khi nó ghi "Normal" thì game báo "Switched to Ultra", và ngược lại. Ảnh mẫu
đặt tên theo chữ trên nút (`saysNormal`, `saysUltra`); chỉ `_difficulty_ready`
đổi chữ đó thành chế độ thật. Không đọc được nút thì tác vụ dừng, không đánh bừa.

Acc chưa có nút này thì luôn là Normal. Nhưng bảng nào mới mở cũng thiếu nút gần một
giây rồi nút mới rơi xuống, nên phải thấy thiếu 4 lần liền mới tính; tính sớm thì
acc đang ở Ultra bị đánh nhầm. Chọn Ultra trên acc không có nút thì tác vụ dừng và báo.

**Boss đã hạ hay chưa đọc ở dòng Score trên bảng boss.** Chưa hạ là "Score 0",
hạ rồi thì có điểm. Danh sách không cho biết: dòng của con đã hạ trông y như cũ.
Nhờ vậy, bắt đầu lại giữa chừng hay đã tự đánh tay một con thì tác vụ vẫn bỏ qua
đúng con đó. Bảng đang mở dần chưa vẽ dòng Score, nên phải thấy có điểm 3 lần
liền và đã đọc được nút độ khó mới tính.

**Thua thì đánh lại không giới hạn** (người dùng chọn vậy). Vòng lặp chỉ tự dừng
khi: đủ 3 con trong ngày; hết boss trong mục Add; game mở bảng mua AP (hết
sushi, không bấm gì trong đó); bấm Challenge 5 lần liền mà không vào trận; hoặc
bấm Ready 5 lần mà trận không bắt đầu.

**Có boss đòi điều kiện đội hình.** Lake Michigan ghi "Deploy at least 3 SSR shiki":
thiếu thì game hiện "You need to deploy at least 3 SSR shikigami to start battle" và
đứng yên ở màn xếp đội. Gặp khi đánh Normal trên acc giả lập (16/12/2026), lúc đó tác
vụ bấm Ready mãi. Giờ nó dừng và nói boss nào; chưa tự thoát ra để đánh con kế tiếp.
Bấm Challenge là game tính con đó vào 3 con trong ngày, không thay bằng con khác được.

**Acc ít Fame chỉ có 2 con một ngày.** Nút "Day." trên bản đồ Area Boss hiện các ô
trong ngày; acc 2305 Fame thấy ô thứ ba ghi "10000 Fame unlocks". Tác vụ không đọc ô
này: nó vẫn thử con thứ ba rồi dừng nhờ giới hạn 5 lần Challenge (chưa chạy thật).

**Độ khó chọn theo từng cửa sổ** (`per_window=True`), vì hai acc mạnh yếu khác nhau
chạy cùng lúc. Hai game Steam trùng tên cửa sổ, mà lựa chọn lưu theo tên, nên quét
lại chỉ nạp cái đã lưu cho cửa sổ **mới thấy**; nạp cho cả cửa sổ đang có thì hai
acc bị kéo về cùng một độ khó. Mở lại tool thì cả hai nhận lựa chọn lưu sau cùng.

Đã chạy thật: 3 boss ở Ultra trên Steam, 3 boss ở Normal trên MuMu, không thua trận
nào. Chưa chạy thật: hai acc khác độ khó cùng lúc. Chưa biết game báo gì khi đánh con
thứ 4 trong ngày.

## Khế linh: đọc số dưới từng con, **không bao giờ bấm dấu +**

Dựng từ hai lượt chơi tay và một buổi chạy thật ngày 18/12/2026 (`recordings/bondling*`,
`bond_challenge1*`, `bond_search*`). Code ở `src/bondling.py`, đọc số ở
`src/bondling_count.py`.

```
bản đồ ── Search (6 sushi) ──> Ready → trận → quà ──> bản đồ
  │                     thắng thì thỉnh thoảng thêm 1 con ngẫu nhiên của bản đồ
  │ số dưới con đã chọn đủ
  v
Pact-forming ── Challenge (6 sushi) ──> Ready → trận → ném đĩa
      ^                                                │
      │     bắt được: thẻ khế linh → quà ──────────────┤
      └── hụt: "Pact Not Formed" ── Try Again ─────────┘
```

Mỗi bản đồ (Heian-Kyo, Ominous Land) có 4 con. Dưới mỗi con là "+" (chưa có) hoặc
"×N" (N con đang chờ, tối đa 99). Tác vụ Search tới khi con đã chọn đủ số người dùng
đặt, rồi bắt từng con tới khi hết, rồi lại Search.

**Dấu + mở Echo Pact, tốn Star Stone.** Tác vụ đọc số trước, chỉ bấm khi đọc ra
×N. Nếu màn Echo Pact vẫn hiện (ví dụ người chơi tự bấm), tác vụ đóng bằng dấu X ở
góc trên, không bao giờ chạm nút "Echo Pact". Bấm X 5 lần mà không đóng thì dừng.

**Đọc số bằng màu, không bằng Otsu.** Chữ màu kem: sáng (≥170) và gần như không màu
(độ bão hoà ≤120). Ở Ominous Land, Otsu chia ranh giới giữa viên thuốc nâu và bầu
trời vàng nhạt, nên trả về cả viên thuốc thành một khối.

- Dấu "+" là một khối gần vuông khoảng 18×18, chỉ 30–50% có mực. Một con khế linh
  trắng đi ngang qua ô số thì to và đặc hơn, nên không bị đọc thành "+".
- Dấu "×" khoảng 7×7 và phải đứng ngay trước chữ số. Mảnh vụn cỡ chữ số của một dấu
  "+" bị che dở không có "×" đi trước, nên không thành số.
- Chữ số cao 12–13 px, so với các ảnh mẫu 10×15 trong `screenshots/Bondling/digits/`
  (`4.png`, `4_b.png`...). Cùng một chữ số vẽ hơi khác nhau giữa hai bản đồ: chữ 4 ở
  Ominous Land chỉ khớp 0,83 với chữ 4 lấy ở Heian-Kyo. Cùng một chữ số với mẫu của
  chính nó đạt 0,92–1,00; các cặp dễ nhầm cao nhất là 5↔6 (0,86), 8↔6 (0,84),
  3↔8 (0,82). Vì vậy chỉ nhận một chữ số khi điểm ≥0,88 và hơn chữ số đứng thứ hai
  ít nhất 0,06. Trước khi có mẫu số 8, chữ 8 từng bị đọc thành 3.

Ô có "×" mà không đọc ra số vẫn nghĩa là còn ít nhất một con. Lúc đang bắt thì vậy là
đủ để vào bắt. Lúc đang tích thì tác vụ Search thêm 5 lượt chờ số đọc được, rồi coi
như đã đủ số và chuyển sang bắt, thay vì Search mãi. Ô bị che hẳn (không thấy "+"
lẫn "×") thì chờ; quá 5 lượt mà đang tích thì Search, vì Search không cần biết số.
Đang bắt mà thấy "+" thì phải thấy 2 lượt liền mới thôi bắt, và dù thế nào cũng
không bấm vào "+".

Thấy chữ số mới hay một bản đồ vẽ khác: cắt thêm mẫu bằng cách lưu ảnh bản đồ (cỡ
1122×633) rồi lấy cửa sổ quanh chữ số như `bondling_count.digit_window`, đặt tên
`<số>_<chữ cái>.png`.

**Còn con thì ở lại Pact-forming.** Bắt được (thấy thẻ khế linh) thì đọc "Remaining:
N/99" dưới nút Challenge: khác 0 thì đánh tiếp, bằng 0 hoặc đọc không ra sau 3 lượt thì
quay ra bản đồ đọc lại số. Chỉ cần biết chữ số đầu có phải số 0 không (số 0 thật từ 0,88,
số 9 giống nhất chỉ 0,82). Màn Pact-forming do người chơi mở sẵn
thì đọc tên con (đúng con 0,94 trở lên, khác con cao nhất 0,53): đúng con đã chọn thì đánh
luôn, khác con thì quay ra. Chưa có ảnh tên Seductress và Fox Fire
(`screenshots/Bondling/names/`): chọn hai con này mà tên lạ thì tin là người chơi mở đúng.

**Cài đặt bắt do game nhớ.** Loại đĩa, Commune with Runes và Auto pact-form người
chơi chọn trong game (Setting On ở màn Pact-forming). Tắt Auto pact-form thì sau mỗi
trận game dừng ở màn chọn đĩa (143/2/0) và tác vụ để yên màn đó, nên ghi chú trong
app yêu cầu bật. Bắt hụt thì chờ game tự thử lại (2 giây đếm ngược); 6 giây không
thử thì tác vụ bấm Try Again. Bắt hụt không trừ số con, chỉ tốn đĩa.

**Bắt hụt thì Cancel lấy quà** (tuỳ chọn, mặc định tắt) là mẹo của người chơi: cố tình
bắt hụt để lấy quà mà giữ con khế linh. Mỗi lần chạy, tác vụ mở Setting On một lần, bật
Auto pact-form, chọn Basic Disc, đặt No cho "Use Disc continuously" và "Line up Bonded
Shikigami first", bấm OK. Ô đã tick nhận bằng màu xanh (0,65 trở lên, ô trống 0). Hụt thì
bấm Cancel rồi Challenge tiếp luôn, vì con khế linh vẫn còn. Chạy thật ngày 23/12/2026:
Cancel xong game về lại màn Pact-forming.

**Search không phải lần nào cũng ra con.** Bốn lần Search liên tiếp ngày 18/12 không
ra con nào, nên số đứng yên lâu là bình thường. Mỗi trận có màn quà, và màn đó được
tính là tiến triển cho bộ chống kẹt.

Hết sushi thì game mở bảng mua, tác vụ dừng mà không bấm gì (dùng lại ảnh mẫu
`AreaBoss/supplies.png`). Ready, "Tap to continue" và màn thua cũng dùng lại ảnh mẫu
của Địa vực và Ngự hồn.

## Phó bản bí mật: tầng cần đánh là tầng ghi **Not cleared**

Dựng ngày 20/12/2026 từ một lượt chơi tay trên MuMu (`recordings/sz_floor1`: qua tầng
1 và 2), vài màn danh sách kéo và chọn tay, cùng một khung hình PC lúc đã xong tuần.
Code ở `src/secret_zone.py`. Mục tiêu là quà mỗi tuần, không phải đua top tốc độ.

**Danh sách 10 tầng tự nói tầng nào cần đánh.** Tầng đã qua hiện giờ đánh, tầng kế
ghi "Not cleared", các tầng sau ghi "Locked". Thắng xong game tự chọn tầng kế. Người
chơi bấm vào tầng đã qua thì hàng đó thành vàng, còn chữ "Not cleared" nằm trên hàng
xám: chữ khớp mẫu như nhau ở cả hai màu, nên hàng đang chọn được nhận bằng **độ bão
hoà màu** quanh chữ (vàng ~83, xám ~10, ngưỡng 40). Con búp bê đứng ở hàng đang chọn
cũng đi theo cú bấm, và đung đưa nên khớp mẫu không ổn (0.65 tới 1.00), không dùng.

**Không thấy "Not cleared" thì kéo danh sách.** Thấy "Locked" thì tầng cần đánh ở
phía trên; chỉ thấy tầng đã qua thì nó ở phía dưới. Mỗi lần kéo trôi khoảng 3 hàng.

**Xong tuần khi thấy hàng tầng 10 mà không còn hàng nào ghi "Not cleared" hay
"Locked".** Tầng mở lần lượt nên tầng 10 đã qua là cả 10 tầng đã qua. Không đọc giờ
đánh hay "Total time": có Secret Zone không hiện giờ. Danh sách đang ở đầu thì kéo
xuống tới khi thấy tầng 10. Phải thấy như vậy 5 lần liền mới tính.

Đội hình khoá thì challenge vào thẳng trận; chưa khoá thì dừng ở Ready (mẫu của Địa
vực). Trận mở ra ở Manual một khung rồi game tự bật Auto, nên chỉ bấm Manual khi nó
còn đó 3 lần liền. Màn thua chưa ghi được: tác vụ dùng màn thua chung của game ("Get
stronger via:" và trống nứt). Mỗi lượt challenge tốn 3 sushi; game mở bảng mua AP thì
dừng, không mua gì.

Chưa chạy thật trọn 10 tầng; mới chạy khô (không bấm) trên MuMu 1600×900.

## Demon Duel: đánh theo nhãn **Suggested**, không biết tên con nào

Dựng ngày 22/12/2026 từ hai trận chơi tay trên PC (`recordings/demon_duel` và
`demon_duel2`: 71 phút, 10.900 khung hình). Ba phần: `src/demon_duel_screen.py` đọc màn hình,
`src/demon_duel_plan.py` quyết định mua gì đặt đâu, `src/demon_duel.py` bấm.

**Đội hình là dòng đầu My Presets.** Bấm Use xong, game tự gắn nhãn Suggested lên các
con thuộc đội hình, cả ở cửa hàng lẫn trên tay. Đang dùng thì nút Use thành Cancel.
Con có nhãn là quân chính, thấy là mua. Con không nhãn là quân tạm: chỉ mua khi bàn
còn chỗ, ưu tiên con đã có một bản, rồi tới con đắt nhất trong 1 tới 3 xu.

**Chữ Prep chưa đủ để biết được đánh.** Lúc trận trước chưa xong, đồng hồ đã ghi Prep
kèm dòng "Waiting for other battles to finish". Dòng đó trong suốt nên khớp ảnh thường
chỉ được 0.6 tới 0.95; so nét chữ nổi thì tách hẳn (trên 0.5 là có). Đồng hồ 3 giây cuối
đổi sang màu đỏ; còn dưới 5 giây thì không kéo gì nữa.

**Những gì trận đánh thật đầu tiên dạy (23/12/2026, hạng 2/8, 35 vòng):**

- Để dành 50 xu ngay từ vòng 1, không mua cấp sớm: thua liên tiếp cũng có thêm xu.
- Còn 52 xu là thôi làm mới cửa hàng: ra thẻ cần mua thì lại phải tiêu vào 50 xu để dành.
- Con 5 xu không có nhãn vẫn mua, để thay quân tạm rẻ nhất. Quân đứng sẵn trên bàn mà
  tool không tự đặt thì coi là quân tạm.
- Vòng Prep không đủ dài cho cả xếp quân lẫn mua sắm, nên lúc giao đấu vẫn mua, bán,
  làm mới. Hiệu ứng chiêu hay che cửa hàng và túi xu: phải hụt nhiều lần liền mới bấm lại.
- Sau Refresh, bài lật khoảng một giây; phải đọc hai lần giống nhau mới quyết định.
- Đổi hai con cùng nhãn cùng giá thì bài trên tay đọc y như cũ. Tool so hình lá bài, nhớ
  hình con đang đứng ở từng ô, và mỗi ô chỉ thử một lần mỗi vòng. Thiếu chỗ này nó đổi
  qua đổi lại hai con mãi.
- Quá 10 lá thì game hiện "Hand full" và không cho đổi quân; đúng 10 lá thì chỉ từ chối
  bán thêm. Gặp vậy thì gắn ngự hồn trước, không gắn được thì bán lá ít cần nhất.
- Từ 100 xu trở lên con số nằm rộng hơn, có ô đọc riêng (`COINS_WIDE_BOX`).
- Đủ cấp cho cả đội hình mà vẫn dư trên 100 xu thì mua EXP tới cấp 9 để có thêm một chỗ.
- Thẻ có dấu tròn ở góc trái là con thứ ba cùng loại: mua vào lên sao ngay, nên mua trước
  hết, kể cả khi đang để dành.
- Đánh xong mà còn chờ người khác ("Waiting for other battles to finish") thì bàn đã mở
  lại: xếp quân, gắn ngự hồn được luôn, không đợi Prep.
- Bàn vòng boss đặt ô khác bàn thường (`Arena`), và có **hai** bàn boss: rắn (nền xanh, vòng 10,
  15, 26) và bộ xương cầm kiếm (nền tím hồng, vòng 20, 33). Bản 3.45 chỉ biết bàn rắn nên ở bàn kia
  kéo quân đều trượt. Bàn đầy thì không còn ô trống để nhìn, nên phân biệt bằng màu nền.

**Đọc bàn cờ:**

| Cần biết | Nhận bằng |
| --- | --- |
| Còn chỗ đặt quân | Bình bên cạnh "3/4" màu vàng (1.000+ điểm ảnh), hết chỗ thì tối (dưới 100) |
| Ô trống | Con búp bê trắng ở từng ô, khớp trên 0.70 |
| Bài trên tay | Dấu cấp ở góc trái mỗi lá, luôn cùng một hàng |
| Nhãn Suggested trên tay | Khớp trên 0.62: bị chiêu che một nửa vẫn 0.63+, không nhãn thì tối đa 0.5 |
| Ngự hồn, ấn | Nhãn tên màu trắng dọc đáy lá, không có dấu cấp |
| Cỡ đội hình | Đếm ô chân dung ở dòng đầu My Presets |
| Đã có một bản | Khung vàng quanh lá ở cửa hàng (nhấp nháy, nên có lúc hụt) |
| Máu của mình | Dòng có vòng vàng quanh ảnh; vòng vơi theo máu nên phải khớp với số |

Số nào không đọc chắc thì coi như không đọc được, và vòng đó không tiêu tiền.

**Tới cấp bằng số con trong đội hình thì ngưng mua EXP**, xu dư dồn vào làm mới cửa
hàng: mỗi cấp là một chỗ trên bàn, nên cấp đó vừa đủ chỗ cho cả đội. Không đếm được thì
dùng cấp 8.

**Ấn** (emblem) kéo vào quân như ngự hồn. Con đã có hệ đó thì game từ chối, tác vụ thử
con khác. Tay cầm tối đa 10 lá.

**Lá "Emblem found" và "Soul found"** phải bấm Use rồi chọn 1 trong 3 (chọn ngẫu nhiên). Bảng
chọn che bàn cho tới khi chọn xong. Tới bản 3.55 tool chỉ biết tiêu đề "Emblem found" nên gặp
"Soul found" thì đứng nhìn (log và ảnh user gửi 30/12/2026). Giờ nhận bằng dòng "Please select any
one to obtain" ở dưới, vì bảng nào cũng có: 0,94 trở lên trên bảng chọn, 28.634 khung hình
còn lại cao nhất 0,70 (khung đang trượt ra) rồi 0,51.

**Thả bài lên quân đang đứng thì đổi chỗ**, kể cả khi bàn đầy (giây 583,9: bàn 5/5, con
cũ về tay). Thả vào ô trống lúc bàn đầy thì game báo "Max shikigami deployed".

**Hai con giống nhau trên bàn làm yếu đội hình.** Tool không biết tên con nào, nên bấm vào
từng con đang đứng (chỉ khi bàn đầy) và so ảnh chân dung ở bảng thông tin. Con trùng bị thay
trước. Con đứng sai hàng thì kéo về đúng hàng, rồi nhìn lại bàn xem đã sang chưa.

**Một con cao ở hàng sau che được ô trống phía trước nó.** Trước khi kéo một con sang hàng khác,
tool bấm xem ô đó còn đúng con đã đặt không; không thì quên ô đó, chứ không kéo nhầm con phía sau.

**Acc chưa đánh lần nào** thì bấm Battle hiện bảng "Start tutorials?" đè lên sảnh. Tool bấm
Skip; không thì nó che số Itachi tuần và tác vụ dừng.

**Đã đánh thật ba trận (23/12/2026): hạng 2, 2, rồi 1.** Trận thứ ba tool đánh một mình từ đầu
tới cuối, đủ 600/600 Itachi thì tự dừng ở sảnh. Chưa gặp thật: bị loại sớm, dòng đầu My Presets
trống, cấp 10. Bấm Bắt đầu giữa trận thì quân đứng sẵn trên bàn bị coi là quân tạm.

## Phụ bản ngự hồn: nhận biết nút bằng **màu**, không phải hình

Nút "Fight" trong phòng co-op có hai trạng thái: **vàng** khi bấm được, **xám**
khi chưa đủ người. Cả hai cùng một chữ, cùng một khung.

So khớp ảnh **không tách được**, và đây là số đo chứ không phải phỏng đoán:

| Cách | Cách biệt giữa vàng và xám |
| --- | --- |
| Ảnh xám (mặc định của app) | 0.00 — khớp **cả hai** ở 0.94 |
| Ảnh màu | 0.04 — vẫn không dùng được |
| **Bão hoà màu (HSV)** | **144.5** — vàng 149, xám 4.5 |

Lý do so khớp thất bại: `TM_CCOEFF_NORMED` trừ giá trị trung bình trước khi so,
nên một khối màu lệch đều nhau gần như bị triệt tiêu.

Nên có hai tầng, mỗi tầng dùng đúng công cụ:

1. `fight.png` so ảnh xám → **"đang ở trong phòng"** (cố ý khớp cả hai trạng
   thái; cách biệt 0.684 so với các màn khác)
2. Bão hoà vùng nút ≥ 80 → **"nút bấm được"**

Tầng 2 quan trọng hơn vẻ ngoài: **3 giây sau mỗi trận**, phòng đã hiện lại
nhưng đồng đội chưa quay về, nút còn xám. Bot chỉ so hình dạng sẽ bấm ngay lúc
đó, mỗi vòng.

**Bảng "You have too many Souls".** Kho ngự hồn vượt giới hạn thì game hỏi ngay trên màn
nhận thưởng; tác vụ bấm **Dismiss** rồi chạy tiếp, không bao giờ bấm Clear Now. Phải xử lý
trước màn thưởng: "Tap to continue" vẫn khớp xuyên qua lớp tối nên bot từng bấm mãi phía sau
bảng. Ảnh mẫu chỉ cắt **phần chữ**, vì bảng khác (Cancel / Confirm) dùng đúng cặp nút đỏ,
vàng đó: so cả nút thì nhầm ở 0.94, so chữ thì còn 0.53 (đúng bảng: từ 0.91).

**Không có vai chủ phòng / thành viên.** Trước đây mỗi cửa sổ phải chọn vai, và
chọn sai là cách duy nhất làm hỏng một phòng: chủ phòng bị đặt nhầm thành
"thành viên" thì ngồi mãi trong phòng đủ người. Giờ mọi cửa sổ chạy cùng một
vòng lặp — chỉ chủ phòng mới có nút Fight, nên cửa sổ thành viên không bao giờ
tìm thấy nó và chỉ bấm qua màn kết thúc.

**Tuỳ chọn "Đi 3 người".** Chỉ cần một đồng đội là nút Fight đã sáng, nên màu
nút không cho biết phòng đã đủ 3 người hay chưa. Ô khách còn trống thì có vòng
dấu "+" (`emptySlot.png`), và bật tuỳ chọn này thì chủ phòng chỉ bấm khi không
còn ô nào có dấu đó.

| Ô khách | Điểm `emptySlot.png` |
| --- | --- |
| Trống | 0.985 – 1.000 |
| Có người | ≤ 0.51 |
| Trống nhưng bị dòng "Invitation sent." che | ~0.55 |

Dòng cuối là lý do phải **chờ 3 giây**: thông báo mời đè lên vòng "+", nhìn
một lần thì giống ô đã có người. Nó tắt trong chưa tới một giây trên mọi bản
ghi, nên phòng phải không có dấu "+" liên tục 3 giây mới bấm, và hễ thấy lại
dấu "+" là đếm lại từ đầu. Bảng mời bạn bè cũng che ô, nhưng nó làm tối cả
màn, nên nút Fight không còn sáng và tầng 2 ở trên đã chặn sẵn.

## Mỗi màn kết thúc có điểm bấm riêng

Một trận có **hai** màn kết thúc, và chúng không giống nhau:

| Màn | Bấm ở | Vì sao |
| --- | --- | --- |
| Victory | **(1055, 445)** | Giữa màn là cụm thức thần, hai avatar phần thưởng ở ~(680,320) và ~(790,320). Bấm vào đó **mở thứ khác** chứ không thoát — đây là lỗi làm run thật đứng lại. Góc phải dưới là nền đất trống trên mọi khung đã ghi |
| Tap to continue | (561, 316) | Bấm đâu cũng được, giữa màn là đủ |

## Đếm trận: theo **cạnh lên**, có chống dội

Màn kết thúc đứng vài giây, bot quét mỗi giây — đếm theo vòng quét sẽ ra 4–5
trận cho một trận thật. Bot nhớ trạng thái vòng trước, chỉ +1 khi màn hình
*chuyển vào* trạng thái kết thúc.

Chỉ vậy vẫn chưa đủ: giữa màn Victory và màn daruma có **một nhịp không khớp
template nào**, và xoá cờ ngay nhịp đó khiến màn thứ hai bị tính thành trận
mới. Log chạy thật cho thấy 3 trận trong 44 giây, hai trận cách nhau 6 và 16
giây. Giờ phải **4 vòng liên tiếp** vắng mặt mới xoá cờ.

Cả hai lỗi trên chỉ lộ khi chạy thật — bản ghi màn hình không cho thấy được.

Đếm ở đây **đáng tin**, khác cái đã bỏ ở Phá Kết Giới: raid phải suy ra số trận
từ việc bắt gặp bảng thưởng (bỏ sót là lệch dần), còn ở đây bot đếm chính hành
động nó vừa làm.

Ô "Dừng sau" là `QSpinBox` với `specialValueText` — đặt về 0 thì hiện chữ
**"Không giới hạn"** thay vì số 0, nên không có giá trị ma nào phải giải thích.

## Khi nào mới được đọc số vé

Vùng đếm vé là **một hình chữ nhật toạ độ cố định** ở góc trên phải của bảng kết
giới. Trước đây vòng lặp đọc nó ở **đầu mỗi vòng, vô điều kiện** — kể cả lúc
đang trong trận, khi ô đó đang là hiệu ứng/nền trời. Bộ tách chữ số tìm ra một
số "0" đủ giống trong đó, và run bị dừng giữa trận dù còn vé.

Giờ có hai lớp chặn:

1. **Chỉ đọc khi đã xác nhận đang ở bảng.** Ảnh mẫu danh sách địch (`section`)
   là dấu hiệu dương duy nhất cho biết bảng đang hiện và không có gì che. Mọi
   handler trạng thái khác (đang trong trận, popup hồi chiêu, bảng nhận thưởng,
   nhắc sẵn sàng, nút START, cửa vào kết giới) chạy **trước** và cắt vòng lặp —
   nên kể cả `section` khớp nhầm với ảnh trong trận thì "đang trong trận" vẫn
   thắng.
2. **Một lần đọc không đủ.** Phải đọc ra 0 **3 lần liên tiếp**, cách nhau 1
   giây, mới kết luận hết vé. Màn hình đang trượt vào có thể che ô đếm đúng một
   khung hình.

Trong lúc chờ xác nhận, bot **đứng im chứ không bấm đánh** — bấm là vào trận, và
lần đọc kế tiếp lại rơi vào màn hình sai. Đọc ra khác 0 là đếm lại từ đầu.

Tắt "Tự dừng khi hết vé" thì hết vé bot cũng không bấm nữa, chỉ nằm chờ.

## Đọc số vé

Bộ đếm góc phải trên hiện `0/30`. Bot **không** so khớp cả chuỗi đó, vì hai lý
do khiến cách ấy không bao giờ đúng:

- `0/30` là chuỗi con của `10/30` — template trượt sẽ khớp cả hai, tức là báo
  hết vé ngay cả khi còn 10 vé.
- Chữ căn giữa trong khung, nên mọi ký tự dịch ngang khi tử số thêm chữ số;
  toạ độ cố định cũng không tin được.

Cách làm: cắt dải chữ, tách thành từng ký tự bằng ngưỡng sáng, rồi **chỉ so ký
tự trái nhất** — chữ số đầu của tử số — với mẫu `0` (`ticketZero.png`, cắt từ
màn hình thật). Đúng với mọi mẫu số, `/30` hay `/50`.

Đo trên khung hình thật: `0` = **1.000**, `3` = 0.357, `/` = −0.363, và mô
phỏng tử số hai chữ số = −0.380. Ngưỡng đặt 0.72.

## Khi bị kẹt: báo, rồi tự dừng

Log sáu tuần của một người chơi có 19 đợt Phá Kết Giới đứng trước màn hình không
nhận ra, đợt dài nhất 2 giờ 44 phút, và một đợt bấm đúng một thẻ 2.695 lần trong
73 phút. Tất cả chỉ nằm trong log, không ai hay. Hai kiểu đó khác hẳn nhau (một
bên không khớp mẫu nào, một bên khớp mãi một mẫu), nên `stall.py` không đếm số
lần nhận ra màn hình mà đo **bao lâu rồi chưa có tiến triển**.

| Tác vụ | Báo sau | Dừng sau | Thế nào là có tiến triển |
|---|---|---|---|
| Phá Kết Giới | 5 phút | 10 phút | xong, đang đánh hoặc thua một trận |
| Thám hiểm chương | 5 phút | 15 phút | vào được trận, nhận thưởng |
| Ném đậu | 5 phút | 15 phút | ném xong một vòng |
| Địa vực | 5 phút | 15 phút | vào trận, có kết quả |
| Phụ bản ngự hồn | 10 phút | 30 phút | có màn kết quả |
| Event | 10 phút | 30 phút | hình trong game còn thay đổi |
| Đấu PvP | 15 phút | 30 phút | có kết quả, hoặc nút cần bấm hiện ra |

Cả hai lần đều lưu ảnh vào `logs/ket/` (giữ 20 ảnh mới nhất), là thứ cần có để
dạy tool nhận ra màn đó. Dừng vì kẹt được báo như lỗi.

- Tiến triển tính lúc màn hình **hiện ra**, không phải lúc nó còn đó: bảng thưởng
  bấm mãi không đóng vẫn là kẹt.
- Chờ có chủ đích thì đồng hồ về 0: hồi chiêu phá kết giới hội, hết vé mà tắt "Tự
  dừng khi hết vé", phòng ngự hồn chưa đủ người, màn xếp đội để bạn tự bấm.
- Lúc tạm dừng, chuột đang nằm trên game, không chụp được cửa sổ, hay máy ngủ thì
  **không tính giờ**, nhưng cũng không xoá giờ đã tính.
- Thám hiểm đi phá kết giới mà kẹt thì bỏ phá, về farm tiếp tới hết lượt chạy.

Viết tác vụ mới: gọi `self._end_pass()` sau mỗi `_step()`,
`self._stall.moved_on("...")` khi có tiến triển, `self._stall.restart()` khi chờ
có chủ đích. `tests/test_stall.py` tự bắt mọi tác vụ phải có phần này.

## Lời mời truy (co-op Wanted Quest)

Người chơi khác mời truy thì hộp thoại đè lên bàn cờ và nuốt mọi click bên
dưới — đây là lý do auto đứng im. Bot nhận diện hộp thoại rồi bấm nút bạn chọn.

Chỉ có hai lựa chọn, **Từ chối** hoặc **Chấp nhận**; hộp thoại luôn được trả
lời. Không có lựa chọn "để nguyên" vì để nguyên chính là trạng thái làm auto
đứng.

Điểm cần lưu ý: bot **bắt buộc thấy cả hai nút** Accept và Decline, đúng thẳng
hàng và cách nhau `WANTED_BUTTON_GAP = 79px`, mới bấm. Chỉ khớp một dấu ✓ xanh
là chưa đủ — game còn nhiều hộp thoại xác nhận khác cũng có dấu ✓, và bấm nhầm
vào đó sẽ gây hậu quả khó lường. Hai nút xếp chồng như vậy chỉ có ở hộp thoại
này.

Hai template (`wantedAccept.png`, `wantedRefuse.png`) cắt sát vào đĩa nút, so
khớp theo **màu** vì chuyển sang ảnh xám thì ✓ xanh và ✗ đỏ gần như giống hệt.
Đo trên khung hình thật: 1.00 khi có hộp thoại, cao nhất 0.58 ở màn hình khác —
ngưỡng đặt 0.75.

## Ném đậu: mời bạn ném cùng

Tắt sẵn; bật thì trước mỗi vòng bot bấm dấu **+** ở góc trái màn hình vào ném
đậu và mời một thẻ trong danh sách (`parade_invite.py`). Xem trên game thật:

- Chạm một thẻ là xong, **không cần người kia đồng ý**. Ô mời trống lại sau mỗi
  vòng nên vòng nào cũng phải mời.
- Mỗi người chỉ được mời 3 lần một ngày. Đủ 3 lần thì họ **vẫn nằm trong danh
  sách**: lúc đầu còn ở chỗ cũ, bấm vào chỉ hiện "This friend has been invited the
  max number of times for today" và bảng không đóng; về sau bị dồn xuống cuối và
  tô xám. Bản đầu gặp một người như vậy là bỏ cả danh sách.
- Bot không đọc dòng chữ đó (nó hiện rất nhanh) mà xem kết quả: bảng còn mở, ô mời
  còn trống thì sang thẻ kế. Thẻ xám thì bỏ qua không bấm, hai thẻ xám liền nhau là
  phần còn lại hết lượt.
- Một trang là 3 hàng 2 thẻ, kéo một lần đúng 3 hàng. Danh sách còn trượt thêm một
  chút sau khi thả nên vị trí hàng được **đo lại từ mép thẻ** sau mỗi lần kéo. Kéo
  mà danh sách không nhích là đã tới cuối; trang cuối có thể lộ thêm hàng thứ tư.
- Lần kéo bị giữ lại vì chuột đang nằm trên game, hay vì bấm Dừng / Tạm dừng,
  **không** phải là tới cuối: đóng bảng, mở lại và đi tiếp từ thẻ đang dở.
- Người hết lượt bị dồn xuống thì những người sau dồn lên, dễ bị bỏ sót, nên đi hết
  tab mà vừa mời được ai thì đi lại từ đầu. Không còn ai mới sang Guildmates; hết cả
  hai thì ném một mình, một giờ sau thử lại.
- Một vòng bị từ chối 16 lần thì vào ném luôn, vòng sau thử tiếp từ chỗ đó, để
  không đứng lâu ở màn hình này. Mỗi tab đi tối đa 9 trang.
- Mỗi lượt quét chỉ làm **một** thao tác, để lời mời truy nã, nút Dừng hay bảng tự
  đóng giữa chừng đều được thấy trước thao tác kế.
- Nút Enter vẫn khớp khi bảng mời đang mở, nên phải mời xong mới được bấm Enter.
- Người được mời **đứng trên cầu**, quanh (414, 414), và bị đọc thành SSR: có
  vòng tám hạt liền ném vào họ. `geometry.is_parade_friend` bỏ qua chỗ đó.
- Freeze và Slow làm vòng dài ra. Trước đây hết 75 giây là ngừng ném dù còn 60
  hạt và 5 con chưa ra; `parade_pace.HeldUp` cộng bù quãng bị giữ, tối đa 60 giây.

## Ném đậu: vì sao SSR/SP đi ngang bị bỏ qua

Sáu con người chơi chỉ ra trong năm vòng ghi hình, và lý do:

| lý do | cách sửa |
|---|---|
| Màu giống đèn lồng, chữ "Miss", con bay, vốn nằm trong nhóm thường | thêm ảnh sạch của chính con đó: ảnh giống nhất thắng |
| Dính con bên cạnh thành khối quá rộng, bị loại trước khi đọc | khối rộng tới 1,9 lần chiều cao vẫn nhận **nếu đọc ra SSR/SP** |

**Chỉ dạy nhóm SSR/SP bằng ảnh có đúng một con.** Đèn lồng, bảng chữ hay con bay dính vào thì tô đen
đi rồi mới dạy: 46 ảnh cũ được tách như vậy, cả 47 ảnh dính trước đó vẫn đọc ra
SSR/SP. Ảnh dính chùm trong nhóm
thường thì **giữ lại**: đã đo, bỏ 41 ảnh dễ nhầm nhất không nhận thêm con SSR
nào, còn 24 trong 12.428 ảnh cũ từ "thường" thành "không rõ", tức là tốn đậu.
Đèn lồng đứng riêng cũng phải ở lại, nếu không bot sẽ ném vào đèn.

Ảnh thêm vào nhóm thường cũng phải rõ: hai ảnh chồn bị cắt nửa người và tối mờ
đủ kéo một con SSR về "thường".

## Đọc bảng kết quả Ném đậu: tên và số mảnh

Ba bài toán nhận dạng trên cùng một bảng, và **cả ba đều từng hỏng theo cùng
một kiểu**: so ảnh trong đó phần lớn pixel là thứ *giống hệt nhau ở mọi thẻ*,
nên hai ảnh đã "đồng ý" với nhau trước khi so đến chỗ thật sự khác.

| chỗ | phần nền chung | hậu quả khi để nguyên |
|---|---|---|
| Số mảnh `x4` | dấu `×` | chữ vàng đọc 3 thành 6; xám hoá còn 0.921 vs 0.918 |
| Tên thức thần | dải ruy băng | Kanko ↔ Kappa 0.938, ngưỡng 0.95 |
| — | — | và hai ảnh **cùng tên** chỉ khớp nhau 0.65–0.74 |

Cách sửa giống nhau: **cắt bỏ phần chung, chỉ so phần riêng.**

- **Số**: cắt riêng chữ số khỏi dấu `×`, nhị phân hoá, so hình dạng. Đúng
  0.51–1.00, sai không quá 0.30.
- **Tên**: cắt sát vùng chữ, và **loại trước theo bề rộng** (lệch quá 1px thì
  không cần so pixel). Nhầm cao nhất tụt 0.938 → **0.787**, biên nới từ 0.012
  lên **0.072**.

Cắt sát còn được một thứ quan trọng hơn con số: nó **khái quát hoá**. Hai ảnh
cùng tên trên ruy băng khác sắc giờ khớp nhau 0.86–0.96, nên một ảnh phủ được
nhiều biến thể. Trước đó thư viện chỉ *thuộc lòng* — mỗi ảnh nhận ra đúng bản
sao của chính nó, nên phải nhét đủ 128 ảnh cho 82 tên.

Ruy băng đổi sắc theo **độ hiếm** thức thần, nên `Koi.png`, `Koi (2).png`,
`Koi (3).png` là ba ảnh của cùng một tên — hậu tố `(n)` bị bỏ khi đọc nhãn. Đo
thật: bỏ hết biến thể chỉ giữ một ảnh mỗi tên thì **7 biến thể mất nhận dạng**,
nên chúng có chỗ đứng.

**Đã thử OCR tự dựng theo từng chữ cái và bỏ.** Ghi lại để đừng ai thử lại mù
quáng: cắt chữ đạt **16/16 tên**, nhưng nhận dạng chỉ **3/16** dù đã thử so
nhị phân co cùng cỡ, so nhị phân giữ cỡ, so ảnh xám, và chuẩn hoá cực ruy băng.
Chữ cái chỉ **7–10 pixel** — sai lệch khử răng cưa theo màu nền lớn ngang khác
biệt giữa hai chữ cái khác nhau. Muốn làm thật cần OCR có mô hình, mà cái rẻ
nhất cũng thêm vài chục MB vào bản build vốn đã bị antivirus soi.

Cách đang dùng: bot **tự lưu ảnh dải tên chưa đọc được** vào
`cache/parade-unknown/`. Xem ảnh, đặt tên file, bỏ vào `screenshots/DemonParade
/names`. Một đợt 259 ảnh cho ra 125 tên khác nhau.

`test_no_two_different_names_look_alike_enough_to_be_confused` chạy đúng đường
so khớp thật và đỏ ngay khi một tên mới bóp biên về không — hỏng lộ ở test, chứ
không phải ở bảng thống kê âm thầm cộng mảnh vào nhầm thức thần.

## Đếm SSR/SP trên bảng kết quả: đọc màu chữ độ hiếm

Mục tiêu của ném đậu là mảnh SSR/SP, mà ô SSR lại là ô bộ đọc kém nhất: số
`x1` quá mảnh để tách nét, tên thì thường chưa có trong thư viện. Trước đây cả
1.227 trận trong log của một user không ghi nhận được mảnh SSR nào, trong khi
cache vẫn lưu ảnh ô Kuzunoha và Higanbana (SSR) mà tool không đọc ra.

Mỗi ô có một chữ cái màu ngay bên trái tên (N, R, SR, SSR), và mép phải của
nó nằm sẵn trong `NAME_BOX`. Đo trên 64 dải tên thật và ảnh mẫu 7 ô (hue
OpenCV 0–179):

| độ hiếm | màu mép chữ | số ảnh |
|---|---|---|
| N | không có điểm ảnh màu (chữ xám) | 17 |
| R | hue 102–103 | 25 |
| SR | hue 141–142 | 20 |
| SSR | hue 17, cam sang vàng | 2 |

Các nhóm cách nhau xa nên dải hue để rộng. **SP chưa từng chụp được**: màu chữ
SP mà không rơi vào dải nào thì đọc là "không rõ" và ô đó được lưu vào
`cache/parade-unknown/` với nhãn `rarity-N`, thay vì đoán sang độ hiếm gần nhất.

Đếm SSR/SP chỉ dựa vào màu chữ, không cần tên hay số, nên ô SSR không đọc được
tên vẫn được tính. Log mỗi vòng ghi `[SSR] ? x? … — SSR/SP: 1`, và thông báo
cuối có `SSR/SP: n`.

## Quỷ vương: chọn con to nhất, rồi dồn đậu vào nó

Ném trúng quỷ vương đã chọn được gấp ba mảnh, nên mảnh SSR/SP gần như chỉ có
đường này: chọn đúng con SSR/SP làm quỷ vương, rồi ném trúng nó.

**Chọn** (`parade_pick.py`). Màn chọn chỉ có ba bóng đen, không tên, không độ
hiếm. Nhưng bóng SSR/SP thường to hơn: trên 205 màn chọn có người gán nhãn, chọn
bóng to nhất (so với cỡ thường gặp ở đúng cột đó, vì ba cột đứng ở độ sâu khác
nhau) chọn trúng SSR/SP 9 trên 13 lần có SSR/SP. Bấm cố định một chỗ như trước
chỉ trúng khoảng một phần ba. SSR/SP chỉ xuất hiện trong khoảng 6% số màn chọn.

**Né con thường đã biết** (`parade_common.py`). Trước khi chọn, tool bấm sáng cả ba
con (thêm khoảng 4 giây, không tốn vé) rồi so với thư viện. Khớp SSR/SP đã biết thì
chọn con đó; nếu không thì bỏ những con đã biết là con thường và những con nhỏ dưới
nửa cỡ thường (SSR/SP nhỏ nhất từng gặp là 0,6), và chọn con to nhất
trong số còn lại. Đo trên 189 màn chọn trên Steam, 22 màn có SSR/SP, mỗi con chỉ so với
các màn khác:

| cách chọn | nhận ra con thường | chọn trúng SSR/SP |
|---|---|---|
| to nhất | – | 15/22 |
| to nhất + né con thường, so từng điểm ảnh | 58% | 17/22 |
| to nhất + né con thường, so màu | 97% | 21–22/22 |

So **màu** (histogram HSV, nửa trên và nửa dưới riêng) chứ không so từng điểm ảnh: cùng
một con đứng ba góc khác nhau ở ba cột nên không khớp chính ảnh của nó ở cột khác, nhưng
màu thì vẫn vậy. SSR/SP giống con thường nhiều nhất là 0,84, ngưỡng là 0,88
(`MATCH_ACCURACY`). Con thường hay gặp lại, SSR/SP thì hiếm khi (9%), nên biết con thường
mới có ích.

Thư viện phát hành kèm là `screenshots/DemonParade/common.npz` (337 bộ màu, tạo bằng
`tools/pack_parade_commons.py`). Tool tự thêm vào `cache/parade-common/`:
sau mỗi vòng trúng quỷ vương, ô có dấu "Pick" cho biết độ hiếm; N, R, SR thì con vừa
chọn được nhớ là con thường. Độ hiếm không đọc được thì không học gì, vì một con SSR/SP
bị ghi nhầm sẽ bị né mãi.

**Chia đậu theo số đậu thật** (`parade_purse.py` đọc số, `parade_pace.py` chia nhịp). Có
250 đậu, hết đậu là vòng kết thúc ngay, còn đậu thừa khi hết vòng thì mất. Trước đây tool
đếm theo số lần bấm nên sai cả hai kiểu: có vòng quỷ vương ra ở giây 57 thì chỉ còn 30
đậu; có vòng trúng thêm Got Beans mà vẫn giữ lại, hết vòng còn 150 đậu (5 trên 19 vòng quay
lại còn thừa từ 60 trở lên). Giờ tool đọc con số ở góc dưới bên trái mỗi lần nhìn sân
(1,2 ms): giữ lại 9 lần ném khi quỷ vương chưa ra, 8 lần cho đoạn cuối khi nó đã qua, phần
còn lại rải đều đến giây 46, cách nhau 0,97 đến 3 giây. Bộ đếm trên cùng về 0 (con thứ 36 đã
vào sân) thì xả hết trong 8 giây, bấm mỗi 0,3 giây: game bỏ những lần bấm sớm hơn 0,97 giây
chứ không để dành, nên bấm mỗi 0,6 giây như trước lại chỉ được một lần ném mỗi 1,36 giây. Không đọc được số thì đếm lùi từ 250, và chỉ tính một lần
ném mỗi 0,97 giây.

**Bám quỷ vương** (`parade_boss.py`). Game tự đánh dấu quỷ vương bằng chữ "Picked" xoay vòng
quanh nó. Tool tìm chữ này trên ảnh xám. Chữ nhỏ dần khi vòng ra phía sau: bằng 0,98 ảnh mẫu
lúc ở trước mặt, 0,79 lúc ở sau lưng. Trước đây chỉ so một cỡ nên không thấy chữ ở hai bên, và
1/3 số lượt đi qua chỉ được nhận ra khi quỷ vương đã tới giữa sân. Giờ so 4 cỡ (`BADGE_SIZES`),
tìm ở nửa độ phân giải rồi xác nhận lại, hết 6,5 ms mỗi khung. Trên 900 khung không có quỷ vương,
điểm cao nhất ở các cỡ này là 0,58, dưới ngưỡng 0,6.

Chữ **không** nằm trên quỷ vương. Nó đi một vòng 4,4 giây, lệch tối đa 96 px mỗi bên. Ở phía
trước, chữ chạy sang phải trong khi quỷ vương đi sang trái (140–170 px/giây), nên trên màn hình
chữ gần như đứng yên. Lấy con gần chữ nhất làm quỷ vương thì hay nhầm con bên cạnh, cái đèn lồng
hoặc nhân vật của mình.

Tool tính ngược: vòng xoay quanh một con đi đều chỉ có một lời giải, nên từ các vị trí và cỡ chữ
đã thấy suy ra quỷ vương ở đâu và đi nhanh bao nhiêu (`fit_walk`). Cỡ chữ cho biết nó đang ở phía
trước hay phía sau, điều mà vị trí trên màn hình không nói được. Thử trên 47 lượt đã quay, chỉ
dùng những gì thấy tới lúc đó: đoán trước 0,65 giây, lệch không quá 40 px ở 74% số lần khi mới
thấy chữ hai lần, và 95% từ lần thứ năm. Thỉnh thoảng quỷ vương đi chậm còn một nửa, nên có thêm
một tốc độ chậm, chỉ chọn khi nó khớp hơn hẳn (`SLOW_WALK_COST`). Chữ hiện xa về bên **phải** chỗ
đang bám mới là lượt mới, vì không con nào đi lùi; lệch xa về bên trái chỉ có nghĩa là lần thấy
đầu bị đoán sai. Cách này cũng nối được khoảng 1–2 giây chữ bị che.

Thân hình chỉ còn dùng để biết chỗ đó còn ai đứng không: quỷ vương trúng đậu thì biến mất ngay, nên 0,6 giây không thấy ai ở đó
là ngừng ném. Freeze thì cả con vật lẫn vòng xoay coi như dừng lại, Slow thì chậm còn một nửa
(đọc chữ Slow sáng ở mép trên, `is_slowed`).

Lúc ném dàn, tool vẫn nhìn sân mỗi 0,2 giây (`LOOK_SECONDS`). Lúc bám thì không ném con nào khác
và bấm mỗi 0,3 giây; game chỉ nhận một lần ném mỗi 0,97 giây, nên số lần bấm trong log lớn hơn
số lần ném thật từ 2 đến 4 lần.

**Ngắm con đi ngang** (`_targets`). Mọi con trong đoàn đi khoảng 145 px/giây (đo 9.960 cặp ảnh
trong 179 ván quay lại), nên trong 0,65 giây đậu bay nó đã đi hết bề ngang của mình, khoảng 95 px.
Trước đây tool ném vào chỗ nó đang đứng, tức là rơi sau lưng. Giờ mọi con đều được đón trước, tính
cả Slow và Freeze.

**SSR/SP đi ngang được ném trước quỷ vương thường** (`_rare_passer_by`). Trúng ai thì quay ra mảnh
của người đó, mà 84% số ván có cả ba ứng viên là con thường. Trong 179 ván đó, con SSR/SP đã biết
có mặt trung bình 3,2 giây mỗi ván nhưng chỉ khoảng 0,8 giây là được ném. Quỷ vương là SSR/SP đã
biết thì vẫn được ưu tiên. Hai thay đổi này mới chạy thật vài ván, chưa đủ để so sánh.

**Đã thử, không hơn:** ném con bay Slow, Freeze, Fast Beans để giữ quỷ vương lâu hơn và bấm mỗi 0,1
giây vào quỷ vương. Xen kẽ với cách trên trong 94 ván: 17,7 mảnh mỗi ván so với 19,1, nên đã bỏ.

Quỷ vương có thể đi qua **hai lần** trong một ván (khoảng 1/4 số ván), lần sau cách lần đầu 20
đến 60 giây; đậu để dành cho lúc cuối cũng dùng cho lần này.

**Ném ngay khi quỷ vương vào sân.** Đậu nổ trúng người quỷ vương vẫn thường ra "Miss": mỗi lần
ném là một lần quay số. Trong 300 lần ném ngắm đúng có 56 lần trúng (19%), nên điều quan trọng
là ném được nhiều lần trong khoảng 7 giây nó ở trên sân, mỗi lần cách nhau 0,97 giây. Trước đây
tool chờ nó đi tới x 900 mới ném; chơi xen kẽ để so thì chờ trúng 7/20 ván, ném ngay trúng 12/21.

Đậu bay từ chỗ nhân vật mình đứng (giữa sân, x khoảng 590) và nổ vào con đầu tiên chắn đường,
nên khi quỷ vương đã đi quá x 400 thì chỉ ném lúc đường trống. Ngừng ném sau 0,6 giây không thấy
nó nữa. Từ lúc bấm đến lúc đậu nổ mất 0,65 giây (150 lần ném), nên đón trước 0,65 giây.

**Giữ đậu cho quỷ vương.** Quỷ vương đi qua sân mất khoảng 7 giây, đủ cho chừng 8 lần
ném thật. Trước khi nó ra, tool luôn chừa lại 9 lần ném (`BOSS_RESERVE_THROWS`); con
cuối đã vào sân mà quỷ vương chưa ra thì xả hết.

Đo trên Steam ngày 27/12/2026, các cách chơi xen kẽ trên hai cửa sổ: bản 3.49 trúng quỷ vương
3/14 ván, 14,8 mảnh mỗi ván; bản này trúng 12/21 ván, 21,1 mảnh mỗi ván.

**Con bay mang nhãn "Assist Up" / "Chance Up" / "Got Beans".** Nhãn treo bên dưới
con bay; tool so ảnh màu (`assistUp.png`, `chanceUp.png`, `gotBeans.png`): nhãn đạt
từ 0,9 trở lên, còn sân khấu tối đa 0,6 với Assist Up và 0,8 với Got Beans. Chance Up
cùng màu xanh với Assist Up nhưng tách được nhờ chữ: trên 1121 khung chạy thật, nhãn
Chance Up đạt trên 0,9, mọi chỗ khác dưới 0,6, và không lần nào hai loại bị nhận
lẫn. Tìm trước ở nửa độ phân giải rồi so lại ở độ phân giải đầy đủ quanh chỗ tìm
được, mất khoảng 18 ms cho cả ba loại. Tool ném vào thân con bay (cao hơn nhãn 90 px,
đón trước 30 px).

- Assist Up, Chance Up: mỗi loại tối đa 2 lần một vòng, cách nhau 1 giây; quỷ vương
  được ưu tiên hơn.
- Got Beans: ném liên tục, cách nhau 0,6 giây, đến khi con bay biến mất (trúng là
  nó rời màn hình, đậu +40), tối đa 15 lần một vòng. Lý do: chạy thật, một lần
  trượt là tool bỏ luôn, mất 40 đậu. Khi quỷ vương đang được bám, Got Beans và quỷ
  vương chia nhau, mỗi bên một lượt ném.

**Lời mời Wanted Quest giữa vòng.** Lời mời của người chơi khác có thể hiện lên
khi đang ném và nằm che sân khấu: chạy thật, nó che quỷ vương suốt một vòng nên
tool không thấy huy hiệu "Picked" lần nào. Vòng ném giờ cũng tìm lời mời (mỗi giây
một lần, vì mỗi lần tìm tốn 30–60 ms) và trả lời theo cài đặt chung như ở ngoài vòng.

Đo thật (10 vòng, 15/11): trúng Assist Up thì chữ "Assist Up" hiện ở góc trên, trúng
Got Beans thì đậu tăng 240 → 280. Chưa thấy Assist Up hay Chance Up làm quỷ vương
SSR/SP dễ trúng hơn: vòng 4 có cả hai mà 48 lần ném vẫn "Miss".

Lý do: ba quỷ vương SSR/SP đã chơi bị ném 9, 43 và 24 lần mà không lần nào trúng
("Miss"), trong khi quỷ vương thường trúng 6/8 vòng.

**Freeze không phải hết vòng.** Freeze giữ cả đoàn đứng yên khoảng 9 giây và phủ
một lớp băng cố định lên mép màn hình, che cả thanh đậu lẫn thanh nút phía
trên. Mẫu `inRound.png` tụt xuống 0,71 dưới lớp băng, trong khi màn chọn quỷ
vương cũng đạt 0,67, nên không ngưỡng nào tách được hai màn này. Trước đây tool
tưởng vòng đã hết, ngừng ném đúng lúc dễ trúng nhất rồi học lại nền khi cả
đoàn đang đứng trong đó. Mà Freeze xảy ra gần như vòng nào cũng có. Mẫu
`inRoundFrozen.png` cắt từ chính lớp băng: đạt 1,00 ở cả ba lần Freeze đã chụp,
và tối đa 0,74 ở mọi màn khác.

**Start không ăn thì chỉ bấm lại Start.** Con đã chọn sáng màu lên, không còn là
bóng đen. Nếu đo lại, tool sẽ bỏ qua nó và chọn đè một con nhỏ hơn: thực tế đã
có lần một con 1,6x bị đổi thành con 0,7x.

**Đổi lượt** (đã bỏ khỏi giao diện từ 2026-11-15 vì người dùng khó hiểu ngưỡng; tool luôn chơi mọi màn chọn, code đổi lượt vẫn giữ trong worker). Mảnh
SSR/SP chỉ đến từ quỷ vương SSR/SP, mà chỉ khoảng 1/16 số màn chọn có SSR/SP.
Khi có, nó thường to hơn hẳn: trong 13 lần SSR/SP xuất hiện trên 205 màn đã gán
nhãn, 9 lần được chọn và có cỡ từ 1,5 đến 3,7 lần cỡ thường, phần lớn trên 1,8.
Nên màn chọn nào có bóng to nhất dưới ngưỡng thì bấm Back, OK ở hộp "pass won't
be returned", ra thị trấn bấm biển Demon Parade để vào lại. Bản PC là đèn lồng
treo, BlueStacks là tấm bảng gỗ; đèn lồng đung đưa nên chỉ đạt 0,73–1,00, còn ở
màn khác thì tối đa 0,46. Thị trấn cũng thoáng hiện giữa các vòng bình thường,
nên chỉ bấm biển khi vừa đổi lượt. Mỗi lần đổi mất một vé và khoảng 12 giây
(chơi một vòng mất hơn một phút).

| ngưỡng | màn được chơi | SSR/SP còn giữ | quỷ vương SSR/SP mỗi giờ | vé mỗi giờ |
|---|---|---|---|---|
| tắt | 100% | 9/13 | 2,0 | 45 |
| 1,5x | 51% | 9/13 | 3,3 | 75 |
| 1,8x | 18% | 8/13 | 5,3 | 135 |
| 2,0x | 11% | 7/13 | 5,6 | 164 |

Bảng này ước lượng trên 205 màn đã gán nhãn, giả định một vòng chơi mất 80 giây và
một lần đổi mất 15 giây.

Trên Steam, kích thước đáng tin kém hơn. Hai đợt test có tổng cộng 137 màn chọn, trong
đó 14 màn có SSR/SP. Con SSR/SP to từ 0,6 đến 3,8 lần cỡ thường, còn con thường mang
đồ to (tượng cáo, tủ gỗ, ếch khổng lồ) lên tới 1,9–2,8. Ngưỡng 1,8 đã bỏ 6 màn có
SSR/SP. Gộp cả hai đợt, đổi lượt ở 1,8x chỉ tốt hơn không đổi chừng 1,6 lần (khoảng
5,2 so với 3,3 quỷ vương SSR/SP mỗi giờ).

**Nhận mặt SSR/SP đã biết** (`parade_rare.py`). Tool bấm thử cả ba
con cho sáng màu (mất thêm khoảng 4 giây), rồi so từng con với thư viện ảnh SSR/SP
đã sáng màu, theo từng cột. Cách so là đối chiếu từng điểm ảnh trong phạm vi bóng,
cho lệch 20 px. Kết quả đo:

- Cùng một con ở cùng cột: 0,72–0,99 (89 cặp trên Steam), và 0,85 giữa giả lập với Steam.
- 848 con thường so với mọi ảnh SSR/SP: tối đa 0,69.

Ngưỡng nhận là 0,78. Khớp thì chọn con đó và chơi, dù nó nhỏ; không khớp thì bỏ
qua con thường đã biết rồi mới xét theo kích thước. Thư viện nằm ở `screenshots/DemonParade/rare/` (19 ảnh ban đầu),
cộng thêm `cache/parade-rare/`. Mọi con đã bấm sáng đều được lưu vào
`cache/parade-pick/` nếu thư mục đó đã được tạo sẵn; con nào là SSR/SP thì chuyển file sang `cache/parade-rare/`. Tên
file (`…_c<cột>_x<trái>_y<trên>.png`) giữ vị trí, còn kênh alpha là bóng của con đó.

**Đếm** (`parade_results.boss_cards`). Ô mảnh của quỷ vương có dấu "Pick" ở góc
trên bên phải; một vòng có thể có hai ô nếu quỷ vương đi qua hai lần. Dấu này đạt
0,96–0,98 trên ô quỷ vương ở giả lập, 0,80–0,84 trên Steam, chỗ khác tối đa 0,49; ngưỡng
là 0,65 (trước là 0,8 nên Steam đếm sót). Log mỗi vòng ghi
`… — boss cards: n, SSR/SP: k`, thông báo cuối có `quỷ vương: n`.

## Ném vào con hiếm: nhận dạng bằng màu

Ném trúng ai mới đáng, nên vòng lặp phải phân biệt được thức thần. Nhận bằng
**màu, không phải bằng hình** — đo chứ không đoán:

| cách so | số cụm từ 220 sprite | cụm chỉ 1 ảnh |
|---|---|---|
| so pixel ảnh cắt | 174 | 150 |
| **biểu đồ hue + saturation** | **62** | 18 |

Thức thần vừa đi vừa xoay, nên dáng đổi nhiều hơn danh tính. Bảng màu thì
không — và mỗi con ở đây được vẽ theo một bảng màu riêng.

Không cần biết tên, chỉ cần bậc hiếm. Thư viện là một thư mục mỗi bậc, nơi ghi trong
`screenshots/DemonParade/rarity.where`; app đọc bản gói `rarity.npz` (`tools/pack_library.py`).

Dấu **gần nhất** quyết định bậc. Vì thế khói nổ, đèn lồng, chữ "Miss" và con chim quà cũng được dạy
là COMMON: không có chúng thì con chim cam và cái đèn vàng bị đọc thành SSR. Ngược lại, chỉ một ảnh
SSR xếp nhầm sang COMMON là con đó bị bỏ qua mãi; `test_no_rare_figure_is_nearest_to_a_common_one`
canh việc này. Ảnh SSR bị dính con bay hay đèn lồng thì bỏ đi, vì màu của nó không còn là của con đó.

**Đậu mới là thứ hết trước, không phải thời gian.** 250 hạt, mỗi phát 10 hạt là
**25 phát**, tiêu sạch trong khoảng 15 giây của vòng 60 giây. Nên vòng lặp
không thể thấy gì ném nấy rồi mong con hiếm nằm trong đó — nó **giữ đậu cho
SP/SSR**, và chỉ trong `DUMP_LAST_SECONDS` cuối mới rải nốt phần thừa vào ai có
mặt, vì đậu không dồn sang vòng sau.

Đây là đảo ngược có chủ đích so với bản trước, vốn xếp hạng mọi con rồi luôn
ném vào con tốt nhất đang có. Xếp hạng thì tiêu ví vào bất kỳ ai đi qua trước.

Vì thế con không có trong thư viện (`None`) **không được ném**, ngược với trực
giác. Giá của hai loại sai không bằng nhau: bỏ sót một SP mất một phát, còn coi
mọi con chưa gán nhãn là đáng ném thì tiêu sạch ví vào con thường và **vẫn** mất
con SP đó.

Chỉ cần gán nhãn **SP/SSR** là bot chạy đúng. Nhưng vẫn giữ ba thư mục N, R, SR
dù không có gì đọc tới chúng: đó là **tập đối chứng âm**. Không có chúng thì
không đo được tần suất một con thường bị đọc nhầm thành SSR, mà mỗi lần nhầm là
phí đúng số đậu cả thiết kế này sinh ra để giữ.

**Trần kích thước là chỗ dễ hỏng nhất.** Đợt gán nhãn đầu đặt trần 250×220 và
cho ra 106 nhóm **không có lấy một SSR hay SP nào**. Thu lại ở 520×420 thì con
SSR đầu tiên hiện ra ngay: **118 rộng × 264 cao**. Trần cũ giết nó bằng **chiều
cao**, không phải chiều rộng — con này cao và hẹp, không hề to bè.

Chi tiết đó đáng nhớ, vì suýt nữa đã sửa nhầm nửa còn lại. Đúng là 34% sprite
thu lại rộng hơn 250 thật, nhưng chúng là **hai con đi sát nhau dính thành một
khối** (xem `MAX_ASPECT`), không phải artwork lớn. Chiều rộng là dấu vết đánh
lạc hướng; chiều cao mới là chỗ mất dữ liệu.

Nếu một bậc hiếm không bao giờ xuất hiện, nới trần trong
`tools/collect_figures.py` trước khi nghi bất cứ thứ gì khác.

Biên hiện tại, đo trên toàn bộ 18.939 cặp khác bậc của 221 ảnh: cặp giống nhau
nhất đạt **0.828** so với ngưỡng **0.85** — chưa con nào bị đọc nhầm bậc, nhưng
biên chỉ **0.022**. `test_no_two_ranks_come_close_to_being_confused` giữ chỗ đó.

Hai phép đo trên dữ liệu thật, sau khi gán nhãn 13 nhóm SP/SSR từ 10 vòng:

- **0/179 báo nhầm.** 179 nhóm người dùng đã xem và loại — tập đối chứng âm
  thật sự — không nhóm nào bị đọc thành SP/SSR. Đây là hướng sai đắt nhất: mỗi
  lần nhầm là phí đúng số đậu cả thiết kế sinh ra để giữ.
- **114/114 dáng nhận ra được** khi bỏ chính nó khỏi thư viện, và không dáng
  nào bị con thường vượt mặt. Có phần vòng quanh, vì các dáng này do chính bước
  gom nhóm ở ngưỡng 0.85 chọn ra; kiểm chứng thật là vòng chạy tới.

Lưu ý một phép đo **sai đề** để đừng ai lặp lại: thử "bỏ-một-ra" cho ra 0%
nhận dạng đúng. Không phải bộ nhận dạng hỏng — thư viện giữ **một ảnh mỗi thức
thần**, nên bỏ ảnh đó ra là không còn gì để khớp. Câu hỏi thật (một *dáng mới*
của con đã biết có đọc đúng không) do bước gom nhóm trả lời: một dáng chỉ vào
được nhóm khi vượt đúng ngưỡng 0.85 đó.

**Đã thử lấy độ hiếm từ dữ liệu wiki và bỏ.** `cache/wiki/shikigami.json` có sẵn
287 thức thần kèm `rarity` và ảnh chính thức — nhìn thì như một đường tắt thay
hẳn việc gán tay. Đo trên Asura (SSR, con đầu tiên xác định được):

| so ảnh chính thức với | điểm |
|---|---|
| sprite Asura trong game | **0.348** |
| một con **R** không liên quan | **0.727** |

Ảnh wiki là chân dung 120×120, sprite là toàn thân nhìn từ xa trên cầu — bảng
màu không cùng một thứ. Dùng nó sẽ xếp Asura vào R. Vẫn phải gán tay.

Dữ liệu wiki vẫn có ích một việc: **đối chiếu nhãn**. Ruy băng trên đầu con
Asura đọc được chữ "As", tra wiki ra đúng một kết quả `Asura → SSR`, xác nhận
nhãn người gán mà không cần tin vào mắt.

## Máy tự gán nhãn con thường

Không cần người nhìn nữa. Luật rút ra từ chính dữ liệu: **nhóm nào xuất hiện ở
≥2 vòng thì là con thường.** Con hiếm ghé đúng một vòng rồi không quay lại, con
thường thì có.

Kiểm trên 192 nhóm người dùng đã gán tay:

| | |
|---|---|
| tự gán đúng con thường | **132 / 179** |
| **con hiếm bị gán nhầm** | **0 / 13** |
| con thường bỏ sót | 47 |

Sai sót chỉ đi theo hướng vô hại: con thường bỏ sót vẫn nằm ở diện "chưa biết"
nên vẫn bị ném — mất chút chọn lọc, không bao giờ mất con hiếm.

```
python tools/grow_library.py --cycles 5 --rounds 10 --hwnd 0x60586
```

Đo thật qua 50 vòng: thư viện con thường 3.204 → 4.446 mẫu, và số nhóm cần mắt
người mỗi 10 vòng tụt từ **192 xuống 33**. Số nhóm tự xếp được mỗi chu kỳ giảm
dần (41 → 60 → 30 → 19 → 26), tức đã gần bão hoà.

Thước đo tiến bộ **không phải** số nhãn, mà là **tỷ lệ hình bóng bị ném** trên
màn: nó bắt đầu ở 100% (quét mù), xuống 33.6% sau đợt gán tay đầu, và mỗi con
thường học thêm lại đẩy nó gần hơn về tỷ lệ hiếm thật.

Quy trình làm giàu dữ liệu:

```
python tools/collect_figures.py 10 --hwnd 0x60586   # mỗi vòng tốn 1 vé
python tools/cluster_figures.py cache/figures --min-sightings 5
# xem cache/label-rarity/_all.png, ghi lại số của những nhóm là SSR/SP
python tools/promote_group.py SSR 003 007
```

`--hwnd` cần khi máy đang mở nhiều client: `find_game_window` trả về cửa sổ đầu
tiên hệ điều hành liệt kê, và trên máy ba cửa sổ nó từng trả về một trận đánh
boss thay vì đám rước.

`promote_group.py` chép **mọi dáng** trong nhóm, không chỉ ảnh trên bảng — với
bậc mà vòng lặp phải hành động theo, một dáng không nhận ra là một lần ném bị
bỏ lỡ.

---

[← Về trang chính](../README.md)
