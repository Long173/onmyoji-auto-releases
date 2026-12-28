"""English for every string the app shows, keyed by its Vietnamese.

Read by :func:`i18n.tr`. A key is the exact Vietnamese text in the source,
including its ``%`` placeholders, which the English must keep in number and
kind; ``tests/test_i18n.py`` checks both, and fails when a string on screen has
no entry here. Game terms follow the English client: Realm Raid, Demon
Parade, Souls, Area Boss, Wanted Quest...
"""
from typing import Dict

EN: Dict[str, str] = {
    "Giả lập":
        "Emulator",
    "Giả lập không nhận lệnh bấm qua ADB. Hãy bật ADB trong cài đặt giả lập (BlueStacks: Cài đặt → Nâng cao → Android Debug Bridge), rồi bấm Bắt đầu lại.":
        "The emulator does not accept taps over ADB. Turn ADB on in the emulator's settings (BlueStacks: Settings → Advanced → Android Debug Bridge), then press Start again.",
    "Không tìm thấy adb của giả lập":
        "The emulator's adb was not found",
    "Trận này bạn mở sẵn, tác vụ không chắc đúng độ khó nên không bấm Ready. Bạn bấm Ready hoặc thoát ra, tác vụ sẽ chạy tiếp.":
        "You opened this battle yourself, so the task cannot be sure of the difficulty and will not press Ready. Press Ready or leave the battle, and the task carries on.",
    "Mục Add chưa có boss nào. Thêm boss trong game rồi bấm Bắt đầu lại.":
        "The Add list has no bosses. Add some in the game, then press Start again.",
    ", bỏ qua %d con không mở được":
        ", skipped %d that would not open",
    "Đã đánh hết mục Add: lượt này hạ %d boss%s.":
        "Every boss in the Add list fought: %d beaten this run%s.",
    "Hôm nay đã hạ đủ %d boss (lượt này hạ %d).":
        "%d bosses already beaten today (%d this run).",
    "Hết sushi: game mở bảng mua AP. Tác vụ không mua gì, dừng sau %d boss đã hạ.":
        "Out of sushi: the game opened the AP shop. The task buys nothing; stopped after %d bosses beaten.",
    "Bấm Challenge %d lần mà game không vào trận (có thể hôm nay đã hết lượt). Lượt này hạ %d boss.":
        "Pressed Challenge %d times and the game never started a battle (today's attempts may be used up). %d bosses beaten this run.",
    "Boss này không chuyển sang %s được. Lượt này hạ %d boss.":
        "This boss could not be switched to %s. %d bosses beaten this run.",
    "Không đọc được độ khó của boss, nên dừng thay vì đánh nhầm. Lượt này hạ %d boss.":
        "Could not read the boss's difficulty, so the task stopped rather than fight the wrong one. %d bosses beaten this run.",
    "Không vào trận được ở boss %d trong mục Add: đội hình chưa đạt điều kiện của boss (ví dụ cần ít nhất 3 SSR). Con này đã tính vào 3 con hôm nay, không đổi sang con khác được: sửa đội hình cho đạt rồi bấm Bắt đầu lại. Lượt này hạ %d boss.":
        "Could not enter battle at boss %d of the Add list: the line-up does not meet the boss's condition (for example at least 3 SSR). That boss already counts as one of today's 3 and cannot be swapped for another: fix the line-up, then press Start again. %d bosses beaten this run.",
    "Acc này chưa có nút chuyển sang Ultra. Chọn Normal rồi bấm Bắt đầu lại. Lượt này hạ %d boss.":
        "This account has no button to switch to Ultra. Choose Normal, then press Start again. %d bosses beaten this run.",
    "Cửa sổ game đã đóng":
        "The game window was closed",
    "Cửa sổ game đang thu nhỏ và không mở lại được — hãy mở nó lên rồi bấm Bắt đầu":
        "The game window is minimised and could not be restored — open it, then press Start",
    "Mất cửa sổ":
        "Window lost",
    "Cửa sổ này chưa được gán tác vụ nào":
        "No task is assigned to this window",
    "Tác vụ “%s” chưa được cài đặt":
        "The task “%s” is not implemented yet",
    "Tác vụ “%s” chưa hỗ trợ bản game Nhật":
        "The task “%s” does not support the Japanese game yet",
    "Tác vụ “%s” chưa hỗ trợ bản game Trung":
        "The task “%s” does not support the Chinese game yet",
    " · thu nhỏ":
        " · minimised",
    "Đã bắt đủ %d con %s.":
        "Captured %d %s, as many as asked.",
    "Hết sushi: game mở bảng mua. Tác vụ không mua gì, dừng sau %d con đã bắt.":
        "Out of sushi: the game opened the shop. The task buys nothing; stopped after %d captured.",
    "Màn Echo Pact không đóng được, dừng để không tiêu Star Stone. Đã bắt %d con.":
        "The Echo Pact screen would not close, so the task stopped rather than spend Star Stones. %d captured.",
    "Không sang được bản đồ %s. Đã bắt %d con.":
        "Could not move to the %s map. %d captured.",
    "Bấm vào %s %d lần mà không mở được màn Pact-forming. Đã bắt %d con.":
        "Pressed %s %d times and the Pact-forming screen never opened. %d captured.",
    "quỷ vương: %d · SSR/SP: %d":
        "boss: %d · SSR/SP: %d",
    "%d mảnh — %s · %s":
        "%d shards — %s · %s",
    "%s Thu được %s":
        "%s Collected %s",
    "%s Đã đổi lượt: %d.":
        "%s Rerolls: %d.",
    "Hết vé ném đậu. Đã chạy %d vòng.":
        "Out of Demon Parade tickets. %d rounds played.",
    "Xong %d vòng ném đậu.":
        "Finished %d Demon Parade rounds.",
    "Ngoài giờ đấu PvP (nút Battle đã thành Prac.) — dừng sau %d trận.":
        "Outside Duel hours (the Battle button turned into Prac.) — stopped after %d battles.",
    "Đã lên Danh sĩ sau %d trận.":
        "Reached Celebrity after %d battles.",
    "Đã đạt %d điểm (mục tiêu %d) sau %d trận.":
        "Reached %d points (target %d) after %d battles.",
    "Không đọc được điểm ở sảnh (có bảng che?). Dừng để không đánh quá mục tiêu (đã đánh %d trận).":
        "Could not read the score in the lobby (is a panel covering it?). Stopped so as not to go past the target (%d battles fought).",
    "Không cuộn được danh sách chương tới Chương %d — danh sách đứng ở Chương %d–%d.":
        "Could not scroll the chapter list to Chapter %d — the list stays at Chapters %d–%d.",
    "Phá kết giới bị kẹt nên tạm bỏ qua. Tác vụ vẫn farm map tiếp, không đi phá nữa cho tới lần chạy sau.":
        "Realm Raid got stuck, so it is skipped for now. The task keeps exploring and will not raid again until the next run.",
    "Không tìm thấy Chương %d trong danh sách bên phải bản đồ — chương này có thể chưa mở":
        "Chapter %d was not found in the list on the right of the map — it may not be unlocked yet",
    "Chương %d chưa mở trên tài khoản này — danh sách chỉ tới Chương %d. Chọn chương đã mở rồi bấm Bắt đầu lại.":
        "Chapter %d is not unlocked on this account — the list only goes to Chapter %d. Choose an unlocked chapter, then press Start again.",
    "Không đăng ký được phím tắt trên hệ điều hành này.":
        "Shortcuts cannot be registered on this system.",
    "Tổ hợp phím không hợp lệ: %s":
        "Not a valid key combination: %s",
    "%s đang được ứng dụng khác dùng — chọn tổ hợp khác.":
        "%s is taken by another app — choose another combination.",
    "Không đăng ký được %s (lỗi %s).":
        "Could not register %s (error %s).",
    "Game đang chạy bằng quyền Administrator nên Windows chặn tool điều khiển nó. Hãy tắt tool rồi mở lại bằng quyền Administrator (chuột phải vào Onmyoji Tool.exe → Run as administrator), hoặc mở game không bằng quyền Administrator.":
        "The game runs as Administrator, so Windows stops the tool from controlling it. Close the tool and open it again as Administrator (right-click Onmyoji Tool.exe → Run as administrator), or start the game without Administrator rights.",
    "Thua một trận — dừng theo cấu hình.":
        "Lost a battle — stopped, as set.",
    "Hết vé phá kết giới.":
        "Out of Realm Raid tickets.",
    "Không tìm thấy cửa sổ game: %s":
        "Game window not found: %s",
    "Thua một trận phá kết giới (lần %d trong lượt chạy này).":
        "Lost a Realm Raid battle (%d this run).",
    "Không chụp được cửa sổ để bắt đầu quay.":
        "Could not capture the window to start recording.",
    "Bản này không ghi được video (thiếu bộ mã hoá).":
        "This build cannot record video (no encoder).",
    "Mất hình quá lâu — đã dừng quay.":
        "No picture for too long — recording stopped.",
    "Đã qua đủ %d tầng Secret Zone tuần này (lượt này qua %d tầng).":
        "All %d Secret Zone floors cleared this week (%d this run).",
    "Không chọn được tầng chưa đánh. Bạn bấm vào tầng ghi Not cleared rồi bấm Bắt đầu lại.":
        "Could not pick an uncleared floor. Tap a floor marked Not cleared, then press Start again.",
    "Hết sushi: game mở bảng mua AP. Tác vụ không mua gì, dừng sau %d tầng đã qua.":
        "Out of sushi: the game opened the AP shop. The task buys nothing; stopped after %d floors cleared.",
    "Secret Zone tuần này đã qua đủ %d tầng từ trước, tác vụ không đánh gì thêm.":
        "All %d Secret Zone floors were already cleared this week; the task fought nothing.",
    "Bấm challenge %d lần mà game không vào trận. Lượt này qua %d tầng.":
        "Pressed challenge %d times and the game never started a battle. %d floors cleared this run.",
    "Không tìm thấy tầng nào ghi Not cleared trong danh sách. Lượt này qua %d tầng.":
        "No floor marked Not cleared in the list. %d floors cleared this run.",
    "Bấm Ready %d lần mà trận không bắt đầu: đội hình chưa hợp lệ. Sửa đội hình rồi bấm Bắt đầu lại.":
        "Pressed Ready %d times and the battle never started: the line-up is not valid. Fix it, then press Start again.",
    "Xong %d trận phụ bản ngự hồn.":
        "Finished %d Souls battles.",
    " Ảnh màn hình lúc kẹt nằm trong logs/ket.":
        " A screenshot from when it got stuck is in logs/ket.",
    "Có thể đang kẹt: %d phút rồi không có tiến triển. Bạn xem lại màn hình game nhé, thêm %d phút nữa vẫn vậy thì tác vụ tự dừng.%s":
        "Possibly stuck: no progress for %d minutes. Please check the game screen; if nothing changes in %d more minutes the task stops by itself.%s",
    "Dừng vì kẹt: %d phút liền không có tiến triển.%s":
        "Stopped because it was stuck: no progress for %d minutes in a row.%s",
    "Mỗi cửa sổ game là một luồng chạy độc lập, chạy đúng một tác vụ do bạn chọn.":
        "Each game window runs on its own, doing exactly one task of your choice.",
    "Bắt đầu tác vụ này":
        "Start this task",
    "Phím tắt":
        "Shortcut",
    "Chưa thấy cửa sổ game nào để chụp — mở game rồi thử lại.":
        "No game window to capture yet — open the game and try again.",
    "Đang mở %d cửa sổ game — bấm vào cửa sổ muốn chụp rồi bấm lại phím tắt.":
        "%d game windows are open — click the one to capture, then press the shortcut again.",
    "Dừng auto đang chạy":
        "Stop the running auto",
    "Dừng và tiếp tục":
        "Stop and continue",
    "Để nguyên":
        "Leave it",
    "Không đổi được mục khởi động cùng Windows. Máy có thể đang bị chính sách hệ thống chặn ghi vào Startup.":
        "Could not change starting with Windows. A system policy may be blocking changes to Startup.",
    "Thoát sẽ dừng toàn bộ auto đang chạy. Muốn tiếp tục chạy thì chọn “Ở lại” rồi thu nhỏ cửa sổ.":
        "Quitting stops every running auto. To keep them running, choose “Stay” and minimise the window.",
    "Thoát":
        "Quit",
    "Ở lại":
        "Stay",
    "Tổng quan":
        "Overview",
    "Bảng điều khiển":
        "Dashboard",
    "Bắt đầu tất cả":
        "Start all",
    "Bách khoa · Âm Dương Sư":
        "Encyclopedia · Onmyoji",
    "Đã lưu. Tác vụ đang chạy vẫn dùng thiết lập cũ — dừng rồi bật lại để áp dụng.":
        "Saved. A running task keeps its old settings — stop and start it again to apply.",
    "Có cửa sổ không khởi động được":
        "Some windows could not start",
    "Chưa chụp được cửa sổ này — cửa sổ game có thể đang thu nhỏ.":
        "Could not capture this window — the game window may be minimised.",
    "Gỡ khỏi %s sẽ dừng auto đang chạy trên cửa sổ này.":
        "Removing it from %s stops the auto running on this window.",
    "Chuyển sang %s sẽ dừng auto đang chạy trên cửa sổ này.":
        "Switching to %s stops the auto running on this window.",
    "“%s” đang chạy %s.":
        "“%s” is running %s.",
    "%s — cài đặt":
        "%s — settings",
    "%s (%d cửa sổ).":
        "%s (%d windows).",
    "%s — hoàn thành":
        "%s — finished",
    "%s — lỗi":
        "%s — error",
    "Một cửa sổ đã dừng: %s":
        "A window stopped: %s",
    "Đóng tool rồi mở lại để đổi ngôn ngữ.":
        "Close the tool and open it again to change the language.",
    "Đã lưu. Cửa sổ đang chạy vẫn dùng thiết lập cũ tới khi khởi động lại tác vụ.":
        "Saved. Running windows keep the old setting until their task is restarted.",
    "Thoát %s":
        "Quit %s",
    "Đang chạy %d cửa sổ.":
        "%d windows running.",
    "Tra cứu offline. %s":
        "Offline reference. %s",
    "Không khởi động được":
        "Could not start",
    "Game đang thu nhỏ nên tác vụ trên %s đang chờ — mở cửa sổ game lên là nó chạy tiếp.":
        "The game is minimised, so the task on %s is waiting — open the game window and it carries on.",
    "tác vụ này":
        "this task",
    "Bấm Đồng bộ để lấy nội dung mới từ Supabase.":
        "Press Sync to fetch new content from Supabase.",
    "Cửa sổ game đã đóng — đã dừng tác vụ đang chạy trên %s.":
        "The game window was closed — the task running on %s was stopped.",
    "một tác vụ khác":
        "another task",
    "%s — cập nhật":
        "%s — update",
    "Không cài được bản mới: %s":
        "Could not install the new version: %s",
    "cài đặt":
        "settings",
    "Nguồn: %s.":
        "Source: %s.",
    "tác vụ":
        "task",
    "Nhấn tổ hợp phím…":
        "Press a key combination…",
    "Chưa đặt":
        "Not set",
    "Tắt":
        "Off",
    "Bỏ phím tắt":
        "Remove the shortcut",
    "Chọn trên màn hình":
        "Pick on screen",
    "Chưa có điểm nào. Bấm “Thêm điểm” rồi nhấn lên ảnh chụp cửa sổ game.":
        "No points yet. Press “Add point”, then click on the game window capture.",
    " giây":
        " s",
    "Thêm điểm":
        "Add point",
    "Chọn lại":
        "Pick again",
    "Xoá":
        "Delete",
    "Chờ sau điểm này":
        "Wait after this point",
    "Thêm điểm %d":
        "Add point %d",
    "Chọn lại điểm %d":
        "Pick point %d again",
    "%s — không dùng được":
        "%s — cannot be used",
    "Chọn chỗ tự nhấn":
        "Pick the spot to press",
    "%d.  %d, %d  ·  %g giây":
        "%d.  %d, %d  ·  %g s",
    "Cửa sổ đang chạy":
        "Windows running",
    "Tổng lượt hôm nay":
        "Runs today",
    "Tác vụ khả dụng":
        "Tasks available",
    "Tổng thời gian":
        "Total time",
    "Bắt đầu":
        "Start",
    "Chụp":
        "Capture",
    "Chụp ảnh cửa sổ game này":
        "Take a screenshot of this game window",
    "Quay video cửa sổ game này":
        "Record a video of this game window",
    "Mở thư mục video đã quay":
        "Open the folder of recorded videos",
    "Đang quay — bấm để dừng và lưu":
        "Recording — press to stop and save",
    "Chưa kết nối được giả lập":
        "Emulator not connected",
    "Đang mở LDPlayer nhưng tool chưa kết nối được. Trong LDPlayer, vào Cài đặt → Cài đặt khác (Other settings) → ADB debugging, chọn “Open local connection”, lưu rồi khởi động lại LDPlayer. Xong bấm “Quét cửa sổ”.":
        "LDPlayer is open, but the tool cannot reach it. In LDPlayer, go to Settings → Other settings → ADB debugging, choose “Open local connection”, save and restart LDPlayer. Then press “Scan windows”.",
    "Chưa thấy cửa sổ game nào. Mở Onmyoji rồi bấm “Quét cửa sổ”.":
        "No game window found yet. Open Onmyoji, then press “Scan windows”.",
    "Cửa sổ":
        "Window",
    "Tác vụ":
        "Task",
    "Trạng thái":
        "Status",
    "Thời gian":
        "Time",
    "Kết thúc":
        "Stop",
    "Dừng tác vụ đang chạy trên cửa sổ này":
        "Stop the task running on this window",
    "Cửa sổ & tác vụ":
        "Windows & tasks",
    "Chưa cài đặt — %s":
        "Not implemented — %s",
    "Dừng tất cả":
        "Stop all",
    "đang nghỉ":
        "idle",
    "Mở %s":
        "Open %s",
    "đang chạy %d cửa sổ":
        "running on %d windows",
    "Dừng tất cả (%d cửa sổ)":
        "Stop all (%d windows)",
    "▶  Bắt đầu tất cả":
        "▶  Start all",
    "▷  Xem video hướng dẫn":
        "▷  Watch the video guide",
    "Mở video hướng dẫn trên YouTube":
        "Open the video guide on YouTube",
    "■  Dừng":
        "■  Stop",
    "Chụp lại":
        "Capture again",
    "Chụp lại cửa sổ game — dùng khi đã chuyển sang màn hình khác":
        "Capture the game window again — use it after moving to another screen",
    "Về mặc định":
        "Back to default",
    "Huỷ":
        "Cancel",
    "Dùng điểm này":
        "Use this point",
    "Bấm vào đúng chỗ muốn auto nhấn — thường là nút bắt đầu của event. Kính lúp phóng to chỗ con trỏ đang chỉ; mũi tên trên bàn phím dịch từng điểm một, giữ Shift để dịch mười điểm. Nếu màn hình nhỏ, ảnh bị thu lại nên chuột không trỏ tới được từng điểm — dùng mũi tên để chỉnh nốt.":
        "Click exactly where the auto should press — usually the event's start button. The magnifier enlarges the spot under the cursor; the arrow keys move one point at a time, hold Shift to move ten. On a small screen the picture is shrunk and the mouse cannot reach every point — finish with the arrow keys.",
    "CỬA SỔ":
        "WINDOW",
    "ĐÃ CHỌN":
        "PICKED",
    "Quay lại điểm %d, %d":
        "Back to point %d, %d",
    "con trỏ  %d, %d":
        "cursor  %d, %d",
    "Các điểm đã chọn hiện trên ảnh kèm số thứ tự — C là chỗ tự nhấn chính, tool nhấn nó trước rồi tới 1, 2, 3…":
        "The picked points show on the picture with their numbers — C is the main spot, pressed first, then 1, 2, 3…",
    "Chưa chụp được cửa sổ game. Mở game lên rồi bấm “Chụp lại” — hoặc bấm Huỷ và giữ nguyên điểm đang có.":
        "The game window could not be captured. Open the game, then press “Capture again” — or press Cancel to keep the current point.",
    "service_role key (để trống nếu bạn là người dùng)":
        "service_role key (leave empty if you are a user)",
    "Mở mục duyệt":
        "Open review",
    "Tự kiểm tra bản mới lúc khởi động.":
        "Checks for a new version at startup.",
    "Chạy từ mã nguồn — không kiểm tra cập nhật.":
        "Running from source — no update check.",
    "Áp dụng cho mọi tác vụ":
        "Applies to every task",
    "Thư mục":
        "Folders",
    "Nơi app lưu ảnh chụp và video. Bấm để mở.":
        "Where the app keeps screenshots and videos. Click to open.",
    "Ảnh chụp":
        "Screenshots",
    "Duyệt góp ý wiki":
        "Review wiki suggestions",
    "Chỉ dành cho người quản lý dữ liệu. Dán service_role key để mở mục duyệt trong trang Bách khoa. Khoá chỉ nằm trên máy này.":
        "For data maintainers only. Paste the service_role key to open the review section in the Encyclopedia page. The key stays on this computer.",
    "Phiên bản":
        "Version",
    "Trang phát hành":
        "Releases page",
    "Liên hệ":
        "Contact",
    "Chưa có khoá — mục duyệt sẽ bị ẩn.":
        "No key — the review section stays hidden.",
    "Dữ liệu: %s":
        "Data: %s",
    "%s Bản mới, ghi chú thay đổi và các bản cũ đều ở đây:":
        "%s New versions, change notes and older versions are all here:",
    "Giấy phép: %s":
        "Licence: %s",
    "Đã nhận khoá service_role. Mở lại trang Bách khoa để thấy mục duyệt.":
        "service_role key received. Reopen the Encyclopedia page to see the review section.",
    "Khoá này không phải service_role (có thể bạn dán anon key).":
        "This is not a service_role key (it may be the anon key).",
    "Cắt":
        "Crop",
    "Vẽ":
        "Draw",
    "Chữ":
        "Text",
    "Đỏ":
        "Red",
    "Vàng":
        "Yellow",
    "Trắng":
        "White",
    "Đen":
        "Black",
    "Ảnh vừa chụp":
        "Screenshot",
    "Cắt lại":
        "Uncrop",
    "Bỏ cắt, lấy lại cả ảnh":
        "Undo the crop and get the whole picture back",
    "Hoàn tác":
        "Undo",
    "Xoá vẽ":
        "Clear drawing",
    "Sao chép":
        "Copy",
    "Lưu…":
        "Save…",
    "Đóng":
        "Close",
    "Lưu ảnh":
        "Save picture",
    "Không lưu được":
        "Could not save",
    "Đã copy vào clipboard, dán được ngay. Kéo khung để giữ lại phần cần, đổi sang Vẽ để khoanh hoặc Chữ rồi bấm vào ảnh để ghi chú, sau đó copy lại hoặc lưu ra file. Đóng thì không lưu gì.":
        "Copied to the clipboard, ready to paste. Drag a frame to keep only the part you need, switch to Draw to circle something or to Text and click the picture to add a note, then copy again or save to a file. Closing saves nothing.",
    "CÔNG CỤ":
        "TOOLS",
    "BÚT":
        "PEN",
    "  (cắt từ %d × %d)":
        "  (cropped from %d × %d)",
    "Không ghi được file:\n%s":
        "Could not write the file:\n%s",
    "F1 TẠM DỪNG · F2 DỪNG HẾT — KHI ĐANG CHỌN APP":
        "F1 PAUSE · F2 STOP ALL · IN THE APP",
    "0 CỬA SỔ NHẬN DIỆN":
        "0 WINDOWS FOUND",
    "Quét cửa sổ":
        "Scan windows",
    "Cài đặt chung":
        "Settings",
    "Nhật ký chạy":
        "Run log",
    "%d CỬA SỔ NHẬN DIỆN":
        "%d WINDOWS FOUND",
    "Tác vụ auto":
        "Auto tasks",
    "Công cụ":
        "Tools",
    "Bách khoa Âm Dương Sư":
        "Onmyoji encyclopedia",
    "thời gian chạy":
        "running time",
    "▶  Bắt đầu":
        "▶  Start",
    "ĐANG CHỜ ẢNH":
        "WAITING FOR A PICTURE",
    "0 cửa sổ":
        "0 windows",
    "Chưa cửa sổ nào chạy tác vụ này. Gán thêm ở dưới.":
        "No window runs this task yet. Assign one below.",
    "Gán thêm cửa sổ":
        "Assign more windows",
    "Cấu hình tác vụ":
        "Task settings",
    "Lời mời truy và thông báo nằm ở “Cài đặt chung” (F9) — chúng đúng cho mọi tác vụ, không riêng tác vụ này.":
        "Wanted Quest invites and notifications are in “Settings” (F9) — they apply to every task, not just this one.",
    "CHƯA CÀI ĐẶT":
        "NOT IMPLEMENTED",
    "Tác vụ này mới chỉ được khai báo để chỗ trong giao diện — chưa có phần chạy thật, nên nút bắt đầu bị khoá.":
        "This task is only declared to hold its place in the app — there is nothing behind it yet, so its start button is locked.",
    "Để làm được cần gì":
        "What it needs",
    "Gỡ cửa sổ này khỏi tác vụ %s":
        "Remove this window from %s",
    "■  Kết thúc":
        "■  Stop",
    "KHÔNG CHỤP ĐƯỢC":
        "CANNOT CAPTURE",
    "Mảnh đã thu":
        "Shards collected",
    "%d mảnh":
        "%d shards",
    "Cửa sổ đang gán tác vụ này":
        "Windows assigned to this task",
    "%d cửa sổ":
        "%d windows",
    "Dừng tác vụ để đổi":
        "Stop the task to change this",
    "và %d thức thần nữa — xem nhật ký chạy":
        "and %d more shikigami — see the run log",
    "Chuyển cửa sổ này sang tác vụ %s":
        "Switch this window to %s",
    "Cập nhật":
        "Update",
    "Để sau":
        "Later",
    "Đang tải 0%":
        "Downloading 0%",
    "Khởi động lại để cài":
        "Restart to install",
    "SẼ THAY THẾ KHI KHỞI ĐỘNG LẠI":
        "REPLACED WHEN THE TOOL RESTARTS",
    "Thử lại":
        "Try again",
    "Không tải được bản mới":
        "Could not download the new version",
    "Có bản mới %s":
        "New version %s",
    "Đã tải xong bản %s":
        "Version %s downloaded",
    "Đang tải %d%%":
        "Downloading %d%%",
    "Đang tải %.0f MB":
        "Downloading %.0f MB",
    "Địa chỉ cập nhật phải dùng HTTPS.":
        "The update address must use HTTPS.",
    "Chưa cấu hình địa chỉ cập nhật.":
        "No update address configured.",
    "Thông tin phiên bản không hợp lệ.":
        "The version information is not valid.",
    "Thông tin phiên bản thiếu 'version' hoặc 'url'.":
        "The version information lacks 'version' or 'url'.",
    "Không tìm thấy bản đã tải.":
        "The downloaded version was not found.",
    "File tải về không khớp mã kiểm tra — đã bỏ. Thử lại sau.":
        "The downloaded file does not match its checksum — discarded. Try again later.",
    "Chưa có bản phát hành nào.":
        "There is no release yet.",
    "Máy chủ trả về lỗi %s.":
        "The server returned error %s.",
    "Không kết nối được: %s":
        "Could not connect: %s",
    "Tải thất bại, máy chủ trả về %s.":
        "Download failed, the server returned %s.",
    "Tải thất bại: %s":
        "Download failed: %s",
    "Đã huỷ tải.":
        "Download cancelled.",
    "Đang có tác vụ chạy.":
        "A task is already running.",
    "Không có tác vụ này.":
        "There is no such task.",
    "Chưa chụp được màn hình. Thử bấm Bắt đầu lại.":
        "No screenshot yet. Try pressing Start again.",
    "Màn hình game đang là %dx%d. Tool mới chạy đúng trên màn hình ngang tỉ lệ 16:9, 16:10 hoặc dài tới 20:9 (ví dụ 1600x900, 2560x1600, 2688x1216).":
        "The game screen is %dx%d. The tool only works on a landscape screen of 16:9, 16:10 or up to 20:9 (for example 1600x900, 2560x1600, 2688x1216).",
    "Máy không cho tool bấm vào game. Tắt rồi bật lại quyền Trợ năng của Onmyoji Tool.":
        "The phone does not let the tool tap the game. Turn Onmyoji Tool's Accessibility permission off and on again.",
    "Lời mời truy":
        "Wanted Quest invites",
    "Từ chối":
        "Refuse",
    "Chấp nhận":
        "Accept",
    "Thông báo khi xong":
        "Notify when finished",
    "Ngừng bấm khi chuột ở trên cửa sổ game":
        "Stop pressing while the mouse is over the game window",
    "Đóng thì thu xuống khay":
        "Close to the tray",
    "Khởi động cùng Windows":
        "Start with Windows",
    "Phím chụp nhanh":
        "Quick capture shortcut",
    "Cỡ chữ":
        "Text size",
    "Ngôn ngữ":
        "Language",
    "Tiếng Việt":
        "Tiếng Việt",
    "Đổi ngôn ngữ thì đóng tool rồi mở lại để áp dụng.":
        "Close the tool and open it again to apply a new language.",
    "Chụp cửa sổ game đang ở trước mà không cần rời game. Để trống là tắt.":
        "Captures the game window in front without leaving the game. Leave it empty to turn it off.",
    "Người khác mời co-op Truy nã: hộp thoại che màn hình và chặn mọi tác vụ tới khi được trả lời, nên auto luôn trả lời thay bạn.":
        "When someone invites you to a co-op Wanted Quest, the dialog covers the screen and blocks every task until it is answered, so the auto always answers for you.",
    "Hiện thông báo của Windows khi một cửa sổ chạy xong tác vụ. Phụ bản ngự hồn đánh đủ số trận đã chọn thì luôn báo, kể cả khi tắt mục này.":
        "Shows a Windows notification when a window finishes its task. Souls always notifies when the chosen number of battles is done, even with this off.",
    "Bật máy là app tự chạy sẵn dưới khay, không hiện cửa sổ. Không tự bắt đầu tác vụ nào — chỉ sẵn ở đó để bạn mở lên dùng. Ghi vào mục Startup của Windows cho riêng tài khoản này, nên bỏ được cả từ đây hoặc từ tab Startup trong Task Manager; app đọc lại từ đó nên hai bên không lệch nhau.":
        "When the computer starts, the app waits in the tray without opening a window. It starts no task — it is just there for you to open. It is written to Windows' Startup for this account only, so you can remove it here or from the Startup tab of Task Manager; the app reads it back from there, so the two never disagree.",
    "Phóng to chữ trong tool. Áp dụng ngay, không cần khởi động lại.":
        "Makes the text in the tool larger. Applies at once, no restart needed.",
    "Số khung mỗi giây khi bấm Quay trên một cửa sổ. Cảnh ít động thì 10 fps khoảng 6 MB/phút, 30 fps khoảng 20 MB/phút; cảnh đánh nhau liên tục có thể lên 26 MB/phút — một đêm là vài GB, nên nhớ bấm Dừng. Tới 15 fps thì tác vụ đang chạy gần như không bị ảnh hưởng (đo được: cú chụp của nó đi từ 16,7 lên 16,9 ms). Ở 30 fps thì cả hai chia nhau đường chụp của Windows và cú chụp của tác vụ chậm gấp đôi — còn 30 lần mỗi giây, vẫn nhiều hơn mức mọi tác vụ trong app cần, nhưng máy yếu thì nên để 10.":
        "Frames per second when you press Record on a window. A calm scene at 10 fps takes about 6 MB a minute, 30 fps about 20 MB a minute; nonstop fighting can reach 26 MB a minute — a night is several GB, so remember to press Stop. Up to 15 fps a running task is hardly affected (measured: its capture went from 16.7 to 16.9 ms). At 30 fps both share Windows' capture path and the task's capture takes twice as long — still 30 a second, more than any task in the app needs, but on a slow computer keep it at 10.",
    "Bấm X thì cửa sổ ẩn xuống khay hệ thống chứ không thoát, auto vẫn chạy tiếp. Mở lại bằng cách nhấn đúp vào biểu tượng ở khay; thoát hẳn thì nhấn phải rồi chọn Thoát. Tắt tuỳ chọn này thì X thoát luôn như trước.":
        "Pressing X hides the window in the system tray instead of quitting, and the autos keep running. Double-click the tray icon to open it again; to quit, right-click it and choose Quit. Turn this off and X quits as before.",
    "Phá Kết Giới":
        "Realm Raid",
    "Tác vụ · Realm Raid":
        "Task · Realm Raid",
    "Phá kết giới của người chơi khác theo vị trí target đã chọn, tự dừng khi hết vé.":
        "Raids other players' realms in the target order you chose, and stops by itself when the tickets run out.",
    "Thua thì đổi danh sách đối thủ":
        "Refresh the opponents after a loss",
    "Tự dừng khi hết vé":
        "Stop when out of tickets",
    "Hết vé thì phá kết giới hội":
        "Out of tickets: raid the guild realms",
    "Thua thì dừng":
        "Stop after a loss",
    "Thua thì thông báo":
        "Notify after a loss",
    "Nhận diện bằng ảnh mẫu trong screenshots/RealmRaid; toạ độ quy theo tỉ lệ cửa sổ nên không phụ thuộc độ phân giải.":
        "Screens are recognised from the sample pictures in screenshots/RealmRaid; positions scale with the window, so the resolution does not matter.",
    "\"Thua thì đổi danh sách\": thua một trận thì bấm Refresh lấy bảng đối thủ mới. Thua là mất luôn lượt ở thẻ đó — thẻ bị khoá y như đã đánh xong nhưng không tính là phá được kết giới, nên bảng đó sẽ không bao giờ tự đổi. Tác vụ nhận ra cả hai đường: bảng kết quả thua ngay sau trận, và dấu thua còn lại trên thẻ khi về danh sách.":
        "\"Refresh the opponents after a loss\": a lost battle makes it press Refresh for a new board of opponents. A loss uses up that card for good — it locks just like a won one but does not count as a raided realm, so that board would never change on its own. The task notices both ways: the defeat panel right after the battle, and the defeat mark left on the card back on the board.",
    "\"Hết vé thì phá kết giới hội\": hết vé cá nhân thì tác vụ bấm sang tab Guild và đánh tiếp ở đó, hết lượt hội mới dừng. Không vào được tab Guild (chưa có hội) thì dừng như thường.":
        "\"Out of tickets: raid the guild realms\": when the personal tickets run out, the task switches to the Guild tab and carries on there, stopping when the guild attempts are used up. Without a guild (no Guild tab) it stops as usual.",
    "\"Thua thì dừng\": thua một trận là tác vụ đóng bảng thua rồi dừng luôn, không tiêu thêm vé. \"Thua thì thông báo\": mỗi trận thua hiện một thông báo của Windows, tác vụ vẫn chạy tiếp (trừ khi bật cả \"Thua thì dừng\").":
        "\"Stop after a loss\": a lost battle makes the task close the defeat panel and stop, spending no more tickets. \"Notify after a loss\": each lost battle shows a Windows notification and the task carries on (unless \"Stop after a loss\" is on too).",
    "Không phụ thuộc tuỳ chọn trên: khi trên bảng không còn kết giới nào đánh được, tác vụ tự bấm Refresh — nếu không thì nó đứng nhìn một bảng đã hết việc. Chỉ làm ở phá kết giới cá nhân; bảng của hội không có nút Refresh nên tác vụ để yên, không bấm gì.":
        "Whatever the options above: when no realm on the board can be fought any more, the task presses Refresh — otherwise it would sit watching a board with nothing left to do. Only for personal raids; the guild board has no Refresh button, so the task leaves it alone.",
    "Ném đậu":
        "Demon Parade",
    "Tác vụ · Demon Parade":
        "Task · Demon Parade",
    "Chơi một mình: vào Demon Parade, chọn thức thần, rải đậu suốt vòng rồi đóng bảng kết quả. Hết vé thì dừng.":
        "Plays solo: enters Demon Parade, picks a shikigami, throws beans for the whole round and closes the results. Stops when out of tickets.",
    "vòng đã chơi":
        "rounds played",
    "Mỗi phát ném":
        "Beans per throw",
    "5 hạt":
        "5 beans",
    "10 hạt":
        "10 beans",
    "Dừng sau":
        "Stop after",
    "Chạy vĩnh viễn":
        "Run forever",
    "Mỗi lượt vào tốn một vé; hết vé thì tự dừng và báo. Bot chọn quỷ vương có bóng to nhất (SSR/SP thường to hơn hẳn), rồi dồn đậu vào nó khi nó ra sân.":
        "Each round costs a ticket; out of tickets, it stops and tells you. The bot picks the boss with the biggest figure (SSR/SP are usually much bigger), then pours beans on it when it walks on.",
    "Mời bạn ném cùng":
        "Invite a friend to help",
    "Mời bạn: trước mỗi vòng, tool mời lần lượt từng người trong tab Friends rồi tới Guildmates. Bạn được thêm mảnh và dễ trúng hơn, họ nhận vài mảnh qua thư. Mỗi người chỉ được mời 3 lần một ngày; hết người thì tool ném một mình.":
        "Inviting: before each round the tool invites one player, going down the Friends tab and then Guildmates. You get more shards and hit more often, they get a few shards by mail. Each player can be invited only 3 times a day; with nobody left, the tool plays alone.",
    "Tác vụ · Event":
        "Task · Event",
    "Tự nhấn một chỗ để đánh event lặp lại, không phụ thuộc chữ trên nút bắt đầu.":
        "Presses one spot over and over to repeat an event, whatever its start button says.",
    "lần nhấn":
        "presses",
    "Chỗ tự nhấn":
        "Spot to press",
    "Nhấn mỗi":
        "Press every",
    "Nhấn thêm sau đó (tuỳ chọn)":
        "Also press after it (optional)",
    "Thêm điểm nếu màn event cần nhấn ở chỗ khác nữa (một tab, một nút xác nhận…): tool nhấn chỗ chính, chờ, rồi lần lượt từng điểm thêm, mỗi điểm chờ số giây riêng, xong lại từ đầu. Để trống thì chỉ nhấn chỗ chính như trước.":
        "Add points if the event screen needs a press somewhere else too (a tab, a confirm button…): the tool presses the main spot, waits, then each extra point in turn with its own wait, and starts over. Leave it empty to press only the main spot, as before.",
    "Tác vụ này không đọc màn hình, chỉ nhấn những chỗ đã chọn và lặp lại. Chữ trên nút bắt đầu mỗi event một khác (Challenge, Fight…) nên không thể nhận diện theo chữ, còn vị trí nút thì không đổi — ở màn event cú nhấn đó vào trận, ở màn kết thúc nó là cú chạm tắt bảng, đang đánh thì nó rơi vào chỗ vô hại. Nó không biết lúc nào hết vé. Số đếm là số lần nhấn, không phải số trận.":
        "This task does not read the screen; it only presses the spots you picked, over and over. Every event's start button says something different (Challenge, Fight…), so it cannot be recognised by its text, but its place does not change — on the event screen that press starts a battle, on the end screen it is the tap that closes the panel, and during the battle it lands somewhere harmless. It cannot tell when the tickets run out. The count is presses, not battles.",
    "Thám hiểm chương":
        "Exploration",
    "Tác vụ · Exploration":
        "Task · Exploration",
    "Đánh quái trong một chương, hiện boss thì đánh boss ngay. Không thấy quái thì kéo bản đồ đi tìm. Xong thì vào lại chương.":
        "Fights the monsters of one chapter and the boss as soon as it shows. Drags the map to look for monsters when none is in sight. When done, enters the chapter again.",
    "trận đã đánh":
        "battles fought",
    "Chương":
        "Chapter",
    "Đủ 30/30 vé thì đi phá kết giới":
        "Raid when tickets reach 30/30",
    "Tự đánh quái trong một chương: thấy quái thì nhấn vào (nhấn là vào trận luôn, không qua bảng xếp đội), không thấy thì kéo bản đồ ngang đi tìm — kéo mà cảnh không nhích thì đã tới rìa, tự đổi chiều. Hiện boss là đánh boss trước, không dọn hết quái thường, vì hạ boss là xong chương. Đánh xong boss game trả về màn chọn chương, tác vụ nhấn lại vào chương cũ và chạy vòng mới. Độ khó (Normal/Hard) lấy theo cái bạn chọn tay lần cuối, tác vụ không đổi. Chương được tìm theo số trong danh sách bên phải bản đồ, tự cuộn danh sách nếu chưa thấy. Nó không biết lúc nào hết sushi: hết thì nó cứ nhấn mãi một con quái mà nó không mất, và ghi cảnh báo vào log. Số đếm là số trận đã vào, không phải số trận thắng.":
        "Fights the monsters of a chapter by itself: it taps a monster it sees (a tap goes straight into battle, no line-up screen) and drags the map sideways to look for one when there is none — if the scene does not move, the edge is reached and it turns round. When the boss shows it fights the boss first rather than clearing every monster, because beating the boss finishes the chapter. After the boss the game goes back to the chapter screen; the task taps the same chapter again and starts a new round. The difficulty (Normal/Hard) is whatever you last chose by hand; the task does not change it. The chapter is found by its number in the list on the right of the map, scrolling the list if needed. It cannot tell when the sushi runs out: then it keeps tapping a monster that never goes away, and writes a warning to the log. The count is battles entered, not battles won.",
    "Bật \"đủ 30/30 vé\": mỗi lần quay về bảng chương, tác vụ đọc ô vé phá kết giới ở thanh trên. Đúng 30/30 thì nó chuyển sang phá kết giới ngay tại cửa sổ này, đánh tới khi hết vé rồi tự quay lại farm map — lặp mãi cho tới khi bạn bấm Dừng. Vé hồi theo giờ và ngừng cộng khi đầy, nên để nguyên 30/30 là phí vé. Nó đọc từng chữ số chứ không so ảnh cả ô, nên 0/30, 6/30 hay 20/30 không thể bị nhận nhầm thành 30/30; đọc không ra thì nó coi như chưa đủ và cứ farm tiếp. Bấm Bắt đầu lúc đang ở bảng phá kết giới (kể cả khi đã hết vé) thì tác vụ tự đóng bảng rồi đi farm. Lưu ý nó vẫn không biết lúc nào hết sushi. Nếu raid kẹt không thoát, sau 15 phút tác vụ tự lấy lại cửa sổ và quay về farm.":
        "With \"Raid when tickets reach 30/30\" on: each time it is back on the chapter screen, the task reads the Realm Raid ticket box in the top bar. At exactly 30/30 it switches to Realm Raid on this same window, raids until the tickets are gone, then goes back to exploring by itself — over and over until you press Stop. Tickets come back by the hour and stop counting when full, so leaving them at 30/30 wastes them. It reads each digit rather than comparing a picture of the whole box, so 0/30, 6/30 or 20/30 cannot be mistaken for 30/30; if it cannot read the box it treats it as not full and keeps exploring. Press Start while on the Realm Raid board (even with no tickets left) and the task closes the board and goes exploring. Note it still cannot tell when the sushi runs out. If a raid gets stuck, the task takes the window back after 15 minutes and returns to exploring.",
    "Phụ bản ngự hồn":
        "Souls",
    "Tác vụ · Souls":
        "Task · Souls",
    "Chạy phòng co-op ngự hồn: cửa sổ có nút Bắt đầu thì tự bấm, mọi cửa sổ tự bấm qua màn kết thúc.":
        "Runs a co-op Souls room: a window with the Start button presses it, every window taps through the end screens.",
    "Đi 3 người":
        "Go as 3",
    "Bật \"Đi 3 người\" thì chủ phòng chỉ bấm Bắt đầu khi cả hai chỗ trống đã có người (không còn ô dấu +). Tắt thì có một đồng đội là bấm, như trước.":
        "With \"Go as 3\" on, the leader only presses Start when both free seats are taken (no + left). Off, one teammate is enough, as before.",
    "Không cần chọn chủ phòng hay thành viên: cửa sổ nào có nút Bắt đầu thì bấm khi phòng đủ người, cửa sổ không có nút đó chỉ bấm qua màn kết thúc. Nút Bắt đầu được nhận biết bằng màu chứ không phải hình dạng — ngay sau mỗi trận nó còn xám vài giây trong lúc đồng đội quay lại.":
        "No need to pick a leader or members: a window with the Start button presses it once the room is full, a window without it only taps through the end screens. The Start button is recognised by its colour, not its shape — right after each battle it stays grey for a few seconds while the teammates come back.",
    "Hết trận đầu, game hỏi có mời lại đồng đội không: tick \"Invite the teammate by default\" rồi bấm OK. Chỉ cần làm một lần — từ đó game tự tạo lại phòng và mời sau mỗi trận, tool không điều khiển việc mời.":
        "After the first battle the game asks whether to invite the teammates again: tick \"Invite the teammate by default\" and press OK. Only once — from then on the game rebuilds the room and invites after every battle; the tool does not handle invites.",
    "Đấu PvP":
        "Duel",
    "Tác vụ · Duel":
        "Task · Duel",
    "Tự vào trận Đấu, bật auto chọn thức thần và auto đánh, chạm qua kết quả rồi đánh tiếp tới khi đạt mục tiêu điểm.":
        "Enters Duel battles, turns on auto shikigami pick and auto battle, taps through the results and fights on until the score target.",
    "Dừng khi đạt":
        "Stop at",
    "Không":
        "None",
    "Danh sĩ":
        "Celebrity",
    "Mở sảnh Đấu (Duel) rồi bấm Bắt đầu. Tác vụ bấm Battle, chờ ghép trận, ở màn chọn thức thần thì bấm Ready (đội hình lấy theo đội đã lưu) hoặc bật Auto Deploy nếu là màn chọn theo lượt, vào trận thì chuyển Manual sang Auto, hết trận thì chạm qua màn kết quả, màn lên bậc và bảng thành tựu (phần thưởng 1/3/5 trận thắng đầu tuần), rồi lặp lại. Thắng hay thua đều đánh tiếp, tụt hạng cũng mặc kệ.":
        "Open the Duel lobby, then press Start. The task presses Battle, waits for a match, presses Ready on the shikigami screen (with your saved line-up) or turns on Auto Deploy on a turn-by-turn pick, switches Manual to Auto in battle, taps through the result, rank-up and achievement screens (the rewards for the week's first 1/3/5 wins), and repeats. Win or lose it fights on, even when the rank drops.",
    "Trước mỗi trận tác vụ đọc điểm dưới bậc ở sảnh (vd 1958/2000); đủ mục tiêu thì dừng. Lên Danh sĩ thì sảnh đếm sao (vd 5/30) chứ không còn điểm 4 chữ số — thấy vậy là biết đã lên Danh sĩ và dừng. Đọc không ra vài lần liền (có bảng che) thì cũng dừng, để không lỡ đánh quá mục tiêu. Hết giờ mở PvP thì nút Battle thành Prac. và tác vụ tự dừng. Từ Danh sĩ trở lên có cấm/chọn thức thần, tác vụ không làm thay được nên nên đặt mục tiêu tối đa là Danh sĩ.":
        "Before each battle the task reads the score under the rank in the lobby (e.g. 1958/2000) and stops at the target. From Celebrity up the lobby counts stars (e.g. 5/30) instead of a 4-digit score — seeing that, it knows Celebrity is reached and stops. If it cannot read the score a few times in a row (a panel in the way) it stops too, so as not to go past the target. When Duel hours end the Battle button turns into Prac. and the task stops. From Celebrity up there are shikigami bans and picks the task cannot do for you, so set the target no higher than Celebrity.",
    "Địa vực":
        "Area Boss",
    "Tác vụ · Area Boss":
        "Task · Area Boss",
    "Đánh lần lượt các boss trong mục Add, thua thì đánh lại, hạ đủ 3 con trong ngày thì dừng.":
        "Fights the bosses in the Add list one after another, retries a loss, and stops once the day's 3 are beaten.",
    "boss đã hạ":
        "bosses beaten",
    "Độ khó":
        "Difficulty",
    "Độ khó chọn riêng cho từng cửa sổ, ngay trên thẻ của nó, nên mỗi acc đánh một độ khó được. Đang chạy thì phải dừng mới đổi được.":
        "The difficulty is chosen per window, on its own card, so each account can fight its own difficulty. Stop a running window to change it.",
    "Thêm boss muốn đánh vào mục Add trong Filter, chọn sẵn đội hình và cấp độ, bật Auto trong trận. Mở Area Boss hoặc bản đồ Thám hiểm rồi bấm Bắt đầu. Tác vụ đánh từ trên xuống, thua thì đánh lại tới khi thắng, con nào hôm nay đã hạ thì bỏ qua, đủ 3 con thì dừng.":
        "Add the bosses you want to the Add list in Filter, set the line-up and level, and turn Auto on in battle. Open Area Boss or the Exploration map, then press Start. The task fights from the top down, retries a loss until it wins, skips a boss already beaten today, and stops at 3.",
    "Nút Difficulty trong game ghi chế độ sẽ chuyển sang, không phải chế độ đang chọn: nút ghi \"Normal\" nghĩa là đang ở Ultra. Ở đây bạn cứ chọn đúng độ khó muốn đánh.":
        "The game's Difficulty button names the mode it will switch to, not the one chosen: a button reading \"Normal\" means Ultra is on. Here, just choose the difficulty you want to fight.",
    "Đánh Normal, có boss đòi điều kiện đội hình (ví dụ ít nhất 3 SSR). Không đạt thì game không cho vào trận và tác vụ dừng ở con đó. Đã bấm Challenge là con đó tính vào 3 con hôm nay, không đổi được, nên hãy xem dòng điều kiện dưới tên boss trong mục Add trước khi bấm Bắt đầu.":
        "On Normal some bosses demand a line-up condition (for example at least 3 SSR). Without it the game refuses the battle and the task stops at that boss. Once Challenge is pressed that boss counts as one of today's 3 and cannot be swapped, so check the condition line under each boss's name in the Add list before pressing Start.",
    "Acc chưa đủ 10000 Fame mỗi ngày chỉ đánh được 2 con. Bạn để đúng 2 con trong mục Add thì tác vụ đánh xong là dừng.":
        "An account below 10000 Fame can only fight 2 a day. Put exactly 2 in the Add list and the task stops after them.",
    "Thua thì thử lại không giới hạn, mỗi lần tốn sushi. Hết sushi thì tác vụ dừng, không mua gì.":
        "A loss is retried without limit, each try costing sushi. Out of sushi, the task stops and buys nothing.",
    "Khế linh":
        "Bondling",
    "Tác vụ · Bondling":
        "Task · Bondling",
    "Search tới khi khế linh đã chọn đủ số, rồi vào bắt từng con tới khi hết. Không bao giờ bấm Echo Pact.":
        "Searches until the chosen bondling has stocked up, then captures them one by one until none is left. Never presses Echo Pact.",
    "con đã bắt":
        "captured",
    "Khế linh cần bắt":
        "Bondling to capture",
    "Tích đủ rồi mới bắt":
        "Stock up to",
    " con bắt được":
        " captured",
    "Trước khi chạy, mở Setting On ở màn Pact-forming trong game và BẬT \"Auto pact-form\" cùng \"Use Disc continuously\". Tắt thì game dừng ở màn chọn đĩa sau mỗi trận và tác vụ sẽ đứng chờ. Đã tick Cancel lấy quà thì khỏi làm bước này.":
        "Before running, open Setting On on the game's Pact-forming screen and turn ON \"Auto pact-form\" and \"Use Disc continuously\". Without them the game stops at the disc screen after each battle and the task waits there. Not needed with \"Cancel a miss for its rewards\" ticked.",
    "Bắt hụt thì Cancel lấy quà":
        "Cancel a miss for its rewards",
    "Tick \"Bắt hụt thì Cancel lấy quà\" khi muốn nhận quà mà giữ con khế linh: tool tự mở Setting On, chọn Basic Disc và đặt No cho cả hai mục để khó bắt trúng, mỗi lần hụt thì bấm Cancel. Bỏ tick thì tool không đụng tới bảng này, bạn tự chỉnh lại trong game.":
        "Tick \"Cancel a miss for its rewards\" to take the rewards and keep the bondling: the tool opens Setting On itself, picks Basic Disc and sets both choices to No to make a catch unlikely, and presses Cancel on every miss. Unticked, the tool leaves that panel alone; set it back in the game yourself.",
    "Bấm Cancel %d lần mà màn bắt hụt không đóng.":
        "Pressed Cancel %d times and the missed-capture screen never closed.",
    "Không chỉnh được bảng Configuring Pact-forming, tác vụ dừng.":
        "Could not set the Configuring Pact-forming panel; the task stopped.",
    "Không mở được bảng Setting On ở màn Pact-forming, tác vụ dừng.":
        "Could not open Setting On on the Pact-forming screen; the task stopped.",
    "Loại đĩa và Commune with Runes chọn trong game, game tự nhớ; tool không đổi. Khoá đội hình (Line-up) thì game tự Ready, không khoá thì tool bấm Ready giúp.":
        "The disc type and Commune with Runes are chosen in the game, which remembers them; the tool does not change them. With the line-up locked the game presses Ready itself, otherwise the tool presses it for you.",
    "Mở màn Bondling Fairyland rồi bấm Bắt đầu. Tool bấm Search (6 sushi mỗi lần, thắng thì thỉnh thoảng ra một con ngẫu nhiên trong bản đồ) tới khi con đã chọn đủ số, rồi vào bắt từng con tới khi hết, rồi lại Search. Mở sẵn màn Pact-forming của con đã chọn thì tool đánh luôn.":
        "Open the Bondling Fairyland screen, then press Start. The tool presses Search (6 sushi a time; a win now and then brings a random bondling of the map) until the chosen one has stocked up, then captures them one by one until none is left, then Searches again. Started on the chosen bondling's Pact-forming screen, it fights right away.",
    "Ô ghi dấu + (chưa có con nào) tool không bao giờ bấm: nó mở Echo Pact, tốn Star Stone. Hết sushi thì tác vụ dừng, không mua gì.":
        "The tool never presses a slot marked + (none stocked): that opens Echo Pact, which costs Star Stones. Out of sushi, the task stops and buys nothing.",
    "Phó bản bí mật":
        "Secret Zone",
    "Tác vụ · Secret Zone":
        "Task · Secret Zone",
    "Đánh lần lượt các tầng Secret Zone của tuần, thua thì đánh lại, qua đủ 10 tầng thì dừng.":
        "Fights the week's Secret Zone floors in turn, retries a loss, and stops once all 10 are cleared.",
    "tầng đã qua":
        "floors cleared",
    "Mở màn Secret Zone của tuần rồi bấm Bắt đầu. Tác vụ đánh tầng ghi Not cleared, thắng thì game tự sang tầng kế, qua đủ 10 tầng thì dừng. Tầng đã qua thì bỏ qua.":
        "Open the week's Secret Zone screen, then press Start. The task fights the floor marked Not cleared; a win moves the game to the next floor, and it stops once all 10 are cleared. Cleared floors are skipped.",
    "Đội hình bạn chọn sẵn trong game. Khoá đội hình thì vào trận luôn, không khoá thì tác vụ bấm Ready.":
        "Choose the line-up in the game beforehand. With it locked the battle starts at once, otherwise the task presses Ready.",
    "Thua thì đánh lại tầng đó không giới hạn, mỗi lượt tốn 3 sushi. Hết sushi thì tác vụ dừng, không mua gì.":
        "A lost floor is retried without limit, each try costing 3 sushi. Out of sushi, the task stops and buys nothing.",
    "Tác vụ · Demon Duel":
        "Task · Demon Duel",
    "Tự đánh cờ Demon Duel theo đội hình đầu tiên trong My Presets, hết trận thì vào trận mới.":
        "Plays Demon Duel with the first line-up in My Presets, match after match.",
    "trận đã đánh":
        "matches played",
    "Trong game vào Lineup > My Presets, để đội hình muốn đánh ở dòng đầu tiên. Vào trận tác vụ bấm Use đúng dòng đầu đó.":
        "In the game open Lineup > My Presets and put the line-up you want in the first row. In a match the task presses Use on that first row.",
    "Mở màn Demon Duel (có nút Battle) rồi bấm Bắt đầu. Thức thần game ghi Suggested thì mua ngay; đầu trận chưa có thì mua tạm con rẻ cho đủ quân, sau đó thay dần.":
        "Open the Demon Duel screen (the one with Battle), then press Start. Shikigami the game marks Suggested are bought at once; early on, cheap ones fill the board and are replaced later.",
    "Dừng khi đủ Itachi tuần":
        "Stop at the weekly Itachi limit",
    "Bỏ tick thì đánh hoài tới khi bạn bấm Dừng.":
        "Unticked, it plays on until you press Stop.",
    "Không đọc được số Itachi tuần ở sảnh Demon Duel nên tác vụ dừng. Muốn đánh tiếp thì bỏ tick \"Dừng khi đủ Itachi tuần\".":
        "The weekly Itachi count in the Demon Duel lobby could not be read, so the task stopped. To play on, untick \"Stop at the weekly Itachi limit\".",
    "Đã đủ %d/%d Itachi tuần. Lượt này đánh %d trận.":
        "Weekly Itachi reached: %d/%d. Matches played this run: %d.",
    "Bấm Battle %d lần mà game không tìm trận. Lượt này đánh %d trận.":
        "Pressed Battle %d times but the game did not look for a match. Matches played this run: %d.",
    "Không mở được bảng Lineup trong trận Demon Duel nên tác vụ dừng.":
        "The Lineup screen would not open during the Demon Duel match, so the task stopped.",
    "Chưa có đội hình nào ở dòng đầu My Presets. Bạn lưu đội hình muốn đánh lên dòng đầu (Lineup > My Presets) rồi bấm Bắt đầu lại.":
        "The first row of My Presets has no line-up. Save the one you want there (Lineup > My Presets), then press Start again.",
    "Bấm Use %d lần mà game không nhận đội hình.":
        "Pressed Use %d times but the game did not take the line-up.",
    "Sẵn sàng":
        "Ready",
    "Đang chạy":
        "Running",
    "Tạm dừng":
        "Paused",
    "Đã xong":
        "Finished",
    "Trung tâm tác vụ":
        "Task centre",
    "Tìm mình trong game hoặc nhắn qua Facebook để hỏi, góp ý:":
        "Find me in the game or message me on Facebook with questions or ideas:",
    "Tool này miễn phí. Nếu bạn phải trả tiền cho ai để có nó thì bạn đã bị lừa.":
        "This tool is free. If you paid anyone for it, you were scammed.",
    "Tên ingame":
        "In-game name",
    "Quay video":
        "Recording",
    "Chào mừng bạn đến với Onmyoji Tool":
        "Welcome to Onmyoji Tool",
    "Khi có người mời truy nã":
        "When someone sends a Wanted Quest invite",
    "Lời mời che màn hình game nên tool luôn trả lời thay bạn.":
        "The invite covers the game, so the tool always answers it for you.",
    "Trước khi chạy auto":
        "Before you start",
    "Khi chuột nằm trên cửa sổ game":
        "When the mouse is over the game window",
    "Bạn muốn tool làm gì?":
        "What should the tool do?",
    "Ngừng bấm (khuyên dùng)":
        "Stop clicking (recommended)",
    "Để bạn tự thao tác trong game. Đưa chuột ra ngoài là tool bấm tiếp.":
        "So you can use the game yourself. Move the mouse away and it carries on.",
    "Vẫn bấm":
        "Keep clicking",
    "Để chuột đâu cũng được. Di chuột trong game lúc tool đang bấm có thể làm màn hình game bị kéo lệch.":
        "The mouse can be anywhere. Moving it over the game as the tool clicks may drag the game's view.",
    "Đổi lại lúc nào cũng được trong Cài đặt.":
        "You can change this in Settings at any time.",
    " con":
        " bondlings",
}

# contact.LICENCE_NOTE, which the site shows; the app does not.
EN["Được dùng và chia sẻ lại thoải mái, nhưng không được dùng cho mục đích "
   "thương mại — không bán, không cho thuê, không gói kèm dịch vụ có thu phí."] = (
    "Free to use and to share, but not for commercial purposes — no selling, "
    "no renting, no bundling with a paid service.")

# The chapter list of Exploration: "Chương 1" .. "Chương 28".
EN.update({"Chương %d" % n: "Chapter %d" % n for n in range(1, 29)})
