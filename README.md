# Giọng Ngọc Huyền (thử nghiệm) cho VotriValley

Giọng đọc tiếng Việt dạng Piper (ONNX, khoảng 64 MB). Bản thử nghiệm, mới học khoảng 75 vòng nên tiếng còn thô. **Các app VotriValley chưa đọc được bằng giọng này**, sẽ bổ sung sau.

Dùng thử trên máy tính đã cài `piper-tts`:

    python -m piper -m vi-ngochuyen-thunghiem.onnx -f thu.wav -- "Xin chào các bạn."

## Nguồn và giấy phép
- Âm thanh dùng để huấn luyện được tạo bằng [VieNeu-TTS v3 Turbo](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo), giọng có sẵn "Ngọc Huyền", của Phạm Nguyễn Ngọc Bảo, giấy phép Apache-2.0.
- Huấn luyện tiếp từ giọng nền [vi_VN vais1000 medium](https://huggingface.co/rhasspy/piper-voices/tree/main/vi/vi_VN/vais1000/medium) của Piper; dữ liệu [VAIS-1000](https://ieee-dataport.org/documents/vais-1000-vietnamese-speech-synthesis-corpus), giấy phép CC BY 4.0; giọng nền này học tiếp từ Hi-Fi TTS (CC BY 4.0).
- Câu dùng để đọc mẫu lấy từ Wikipedia tiếng Việt.
- Đây là giọng tổng hợp, không phải bản ghi âm của người thật.
