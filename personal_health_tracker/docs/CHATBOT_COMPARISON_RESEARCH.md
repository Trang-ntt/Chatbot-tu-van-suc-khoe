# So sánh chatbot y tế và các quyết định thiết kế

Ngày rà soát: 01-12-2026

## 1. Nguồn tham khảo và điều rút ra

| Hệ thống / nghiên cứu | Quan sát từ nguồn | Áp dụng vào dự án |
|---|---|---|
| NHS 111 Online | Dùng chuỗi câu hỏi theo triệu chứng để định hướng mức độ chăm sóc; dịch vụ nói rõ không đưa ra chẩn đoán. | Giữ câu hỏi phân biệt và hướng dẫn bước chăm sóc; không quảng bá kết quả là chẩn đoán. |
| Ada, WebMD và ChatGPT (JMIR, 2023) | Trong mẫu nhỏ tại khoa cấp cứu, độ khớp top-1 dao động 30–40%; ChatGPT-3.5 có tỷ lệ phân loại khẩn cấp không an toàn 41%, so với 14% của Ada. | Không lấy độ trôi chảy hội thoại làm bằng chứng độ chính xác; ưu tiên sàng lọc dấu hiệu nguy hiểm và đánh giá riêng triage. |
| Ada và Symptoma (JMIR, 2024) | Người tham gia đánh giá trải nghiệm dễ dùng, nhưng nghiên cứu vẫn ghi nhận các trường hợp có khả năng đe dọa tính mạng bị bỏ sót và lời khuyên triage chưa phù hợp. | Cần bộ ca kiểm thử cấp cứu, kiểm tra phủ định và tình huống triệu chứng không điển hình; không chỉ test câu thông thường. |
| Tổng quan hệ thống về ứng dụng đánh giá triệu chứng và LLM (2025) | Độ chính xác tự phân loại mức độ chăm sóc thay đổi rất rộng giữa các ứng dụng và nhóm ca; không có một con số chung áp dụng cho mọi tình huống. | Đánh giá trên tập kiểm thử tiếng Việt có nhãn, tách nhóm tuổi và mức độ khẩn cấp; không tuyên bố độ chính xác lâm sàng từ benchmark nội bộ. |
| WHO – hướng dẫn quản trị AI đa phương thức (2024) | Nhấn mạnh nguy cơ thông tin sai, thiên lệch theo tuổi/giới, quyền riêng tư, minh bạch và giám sát sau triển khai. | Công khai giới hạn dữ liệu, không suy diễn từ tuổi/giới, giới hạn quyền truy cập lịch sử và chỉ dùng tác vụ AI được xác định rõ. |

## 2. Những khác biệt cần lưu ý

- NHS 111 là hệ thống phân luồng chăm sóc theo quy trình đã thiết kế, không phải chatbot chẩn đoán tự do.
- Ada và Symptoma là sản phẩm kiểm tra triệu chứng chuyên biệt; kết quả nghiên cứu không thể chuyển thẳng thành điểm so sánh cho mô hình đồ án.
- ChatGPT/LLM có thể tạo hội thoại tự nhiên nhưng độ trôi chảy không đảm bảo độ chính xác hoặc an toàn.
- Dự án này giữ mô hình Naive Bayes và dữ liệu triệu chứng hiện có; lớp hội thoại chỉ điều phối tương tác, không thay thế mô hình bằng một LLM khác.

## 3. Việc nâng cấp được chọn

1. Bổ sung hội thoại đa lượt với các ý định giao tiếp phổ biến.
2. Giữ bộ câu hỏi phân biệt và cảnh báo cấp cứu chạy trước câu trả lời yes/no.
3. Trả lời lời khuyên chăm sóc hỗ trợ chung theo triệu chứng, không kê thuốc.
4. Hiển thị nhóm tuổi, nhưng không đưa hệ số tuổi/giới vào mô hình khi ma trận huấn luyện không có hai biến này.
5. Kết nối số đo cá nhân bằng xu hướng và ngưỡng do người dùng thiết lập; không suy ra bệnh từ dữ liệu không có trong tập huấn luyện.
6. Giao diện hội thoại hai cột và lịch sử phiên riêng tư.
7. Kiểm thử các luồng bình thường, nhập tự nhiên, hỏi tư vấn, chỉ số, phân quyền và dấu hiệu cấp cứu.

## 4. Tài liệu nguồn

- WHO, *Ethics and governance of artificial intelligence for health: large multi-modal models* (2024): https://www.who.int/publications/b/70584
- WHO, *WHO releases AI ethics and governance guidance for large multi-modal models* (18-01-2024): https://www.who.int/news/item/18-01-2024-who-releases-ai-ethics-and-governance-guidance-for-large-multi-modal-models
- NHS, *How NHS 111 online works*: https://www.nhs.uk/nhs-services/urgent-and-emergency-care-services/when-to-use-111/how-nhs-111-online-works/
- Fraser et al., *Comparison of Diagnostic and Triage Accuracy of Ada Health and WebMD Symptom Checkers, ChatGPT, and Physicians...* JMIR (2023): https://mhealth.jmir.org/2023/1/e49995
- *Comparison of Two Symptom Checkers (Ada and Symptoma) in the Emergency Department* JMIR (2024): https://www.jmir.org/2024/1/e56514
- *Accuracy of online symptom assessment applications, large language models, and laypeople for self-triage decisions* (2025): https://pmc.ncbi.nlm.nih.gov/articles/PMC11937345/

## 5. Giới hạn so sánh

Đây là rà soát tài liệu công khai, không phải thử nghiệm head-to-head trên cùng bệnh nhân. Chưa thể kết luận chatbot của dự án tốt hơn Ada, Symptoma, NHS 111 hoặc ChatGPT. Muốn so sánh định lượng cần tập tình huống tiếng Việt chuẩn hóa, đáp án chuyên gia, tiêu chí triage và đánh giá độc lập.
