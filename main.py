"""Votri Valley Comics: ghép ảnh thành ebook truyện tranh."""
import sys

if __name__ == '__main__':
    if len(sys.argv) >= 3:  # dòng lệnh: main.py <ảnh|thư mục|cbz> <thư mục lưu> [định dạng...]
        import truyen
        out, *_ = truyen.convert(truyen.collect([sys.argv[1]]), sys.argv[2], 'Truyện',
                                 sys.argv[3:] or ['cbz'], {'preset': truyen.SHARP, })
        print(*out, sep='\n')
    else:
        import gui
        gui.run()
