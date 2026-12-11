# Thiết kế nâng cấp chatbot trò chuyện sức khỏe

## 1. Phân tích hiện trạng

Phiên bản trước có hai giao diện chatbot tách rời: phân tích triệu chứng cho khách và trợ lý cá nhân cho người đăng nhập. Luồng cũ chủ yếu nhận diện cụm triệu chứng, hỏi tối đa năm câu yes/no rồi trả danh sách bệnh. Khi người dùng chào hỏi, hỏi cách chăm sóc hoặc hỏi về chỉ số, hệ thống thường trả lời "chưa nhận diện được triệu chứng". Giao diện chat chỉ là một ô log giới hạn chiều cao, chưa có bố cục hội thoại kiểu ChatGPT và không có lịch sử phiên.

## 2. Thiết kế sau nâng cấp

### 2.1 Luồng hội thoại

1. Người dùng bắt đầu phiên, nhập tuổi; giới tính là tùy chọn.
2. Người dùng mô tả bằng câu tự nhiên, có thể bổ sung hoặc phủ nhận triệu chứng ở nhiều lượt.
3. Bộ nhận diện dùng từ điển, cụm đồng nghĩa và PhoBERT-SimCSE tùy chọn để trích xuất mã triệu chứng.
4. Bộ Naive Bayes hiện tại tiếp tục xếp hạng các bệnh từ ma trận triệu chứng gốc.
5. Nếu cần, thuật toán chọn câu hỏi tiếp theo có khả năng phân biệt các nhóm bệnh đang đứng đầu.
6. Chatbot giải thích triệu chứng đã nhận diện, thông tin tuổi có nguồn, điểm xếp hạng tương đối và gợi ý chăm sóc hỗ trợ chung.
7. Cảnh báo dấu hiệu cấp cứu luôn được xử lý trước câu hỏi yes/no.

### 2.2 Hội thoại tự nhiên

Bổ sung nhận diện ý định hội thoại ở mức nhẹ, có kiểm soát: chào hỏi, giới thiệu khả năng, hỏi lời khuyên, hỏi kết quả và hỏi về chỉ số. Những câu này không bị nhầm thành "triệu chứng không nhận diện". Khi đã có triệu chứng, người dùng có thể hỏi "tôi nên làm gì" và nhận gợi ý chăm sóc dựa trên triệu chứng đã kể mà không mất ngữ cảnh.

Đây là lớp điều phối hội thoại có luật rõ ràng, không phải LLM sinh câu trả lời tự do. Cách làm này giữ nguyên mô hình dữ liệu, tránh tự bịa kiến thức y khoa. Nếu sau này tích hợp LLM, chỉ nên dùng để diễn đạt/tóm tắt nội dung đã được kiểm chứng; không cho LLM tự tạo chẩn đoán, điểm bệnh hay hướng dẫn dùng thuốc.

### 2.3 Tuổi, giới và các chỉ số

- Nhóm tuổi được hiển thị trong hội thoại và lời khuyên thận trọng phù hợp theo nhóm tuổi.
- Giới tính không bắt buộc; nếu không khai báo, chatbot vẫn hoạt động và không suy đoán.
- Bảng tuổi hiện có chỉ cung cấp dữ liệu tham khảo cho một số bệnh; không dùng để loại trừ bệnh.
- Ma trận mô hình hiện tại có triệu chứng và nhãn bệnh, không có AGE/SEX. Không được tự thêm trọng số tuổi/giới.
- SQLite lưu chỉ số huyết áp, cân nặng, đường huyết, nhịp tim và giấc ngủ, nhưng chúng không có trong tập huấn luyện bệnh. Vì vậy chatbot chỉ tóm tắt xu hướng và đối chiếu ngưỡng cá nhân đã cài đặt; không dùng các số đo này để tự suy ra bệnh. Muốn dự báo bệnh từ chỉ số cần bộ dữ liệu có nhãn và các biến đo tương ứng, quy trình huấn luyện/đánh giá riêng và thẩm định chuyên môn.

### 2.4 Giao diện

- Bố cục hai cột kiểu ChatGPT: thanh lịch sử cuộc trò chuyện bên trái, vùng hội thoại bên phải.
- Tin nhắn hiển thị theo bong bóng; ô soạn thảo ở cuối, Enter để gửi, Shift+Enter để xuống dòng.
- Giữ bảng màu xanh lá đang dùng trong hệ thống để không phá vỡ nhận diện giao diện.
- Chat khách và chat cá nhân vẫn tách quyền dữ liệu; lịch sử cá nhân được lưu theo owner_id và kiểm tra quyền ở API.

## 3. An toàn và giới hạn

- Không đưa ra chẩn đoán xác định, kê đơn hoặc liều thuốc.
- Điểm xếp hạng của mô hình không phải xác suất mắc bệnh đã hiệu chuẩn.
- Tần suất triệu chứng trong dữ liệu là tần suất có điều kiện trong tập huấn luyện, không chứng minh quan hệ nhân quả.
- Chỉ số nằm ngoài ngưỡng cá nhân là cảnh báo theo cấu hình người dùng, không phải chẩn đoán.
- Dấu hiệu cấp cứu phải ngắt luồng hỏi đáp và khuyến nghị gọi cấp cứu/đến cơ sở y tế.

## 4. Tiêu chí nghiệm thu

- Khách có thể bắt đầu phiên mà không cần đăng nhập; tuổi bắt buộc để hiển thị nhóm tuổi, giới tính không bắt buộc.
- Chat hỗ trợ chào hỏi, câu hỏi về cách sử dụng, mô tả triệu chứng, câu trả lời yes/no, bổ sung triệu chứng và hỏi lời khuyên.
- Người dùng đăng nhập có thể bắt đầu phiên cá nhân, đọc chỉ số của chính mình và khôi phục lịch sử.
- Người dùng khác không thể xem lịch sử phiên.
- Có tư vấn chăm sóc hỗ trợ, giải thích bệnh và nhắc giới hạn của dữ liệu.
- Dữ liệu tuổi/giới/chỉ số không được tự gán hệ số vào mô hình khi tập huấn luyện không hỗ trợ.
- Kiểm thử API, phân quyền, luồng hội thoại và giao diện trình duyệt phải đạt trước khi merge.
