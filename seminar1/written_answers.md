## Question 3
JPEG and video codecs do this because the human eye is more sensitive to the change in
brightness than in color.

only chroma blur is very subtle, only luma blur is noticably blurred.

Sizes:
4:1:1: 172 KB
4:2:0: 171 KB
4:2:2: 213 KB
4:4:4: 286 KB

## Question 4
ffmpeg uses bicubic by default. other algorithms I tried: neighbor, lanczos, area.
I can barely see the difference between bicubic, lanczos and area. All of these look good.
With neighbor the image looks more 'pixely'. The lines are not smooth but it's like separate pixels are visible.

## Question 5
zigzag goes from low to high frequency, so the high-frequency coefficients
(which quantization turns into zeros) end up together in one long run of zeros
at the end, which RLE/Huffman compress well.

## Question 6
when the quality goes down the quantization steps get bigger. The steps in the table are already
bigger for high frequencies, so those coefficients are the first to round to 0.
at quality 90: 33 of 64 high-freq coefficients are nonzero,
at quality 50: 15 of 64
at quality 20: 5 of 64.
at quality 5 only 3 of 64 coefficients are left (DC + 2 low freq) but the error (MSE) goes up from 12.9 to 135.2.


## Question 8
results:

mine quality 90:                129000 symbols, ~387000 bytes, PSNR 46.37 dB
mine quality 50:                78877 symbols, ~236631 bytes, PSNR 35.16 dB
mine quality 10:                42890 symbols, ~128670 bytes, PSNR 27.90 dB

file size of ffmpeg image:      wc -c q8_ffmeg_31.jpg
PSNR:                           ffmpeg -i q8_ffmpeg_31.jpg -i q8_gray.png -lavfi psnr -f null -

ffmpeg q:v 2:                   95430 bytes, PSNR 47.73 dB
ffmpeg q:v 10:                  48004 bytes, PSNR 35.23 dB
ffmpeg q:v 31:                  26351 bytes, PSNR 28.41 dB

ffmpeg is smaller at the same PSNR because it uses huffman coding on the coefficients,
I only use RLE and store every symbol with a fixed size.


## Question 9
Output: max difference after decode: 1.7053025658242404e-13

Battle:
jpeg  q:v 31: 26351 bytes, PSNR 28.402473 dB, SSIM 0.917272
jpeg2000:     25600 bytes, PSNR 31.278903 dB, SSIM 0.937588

the difference is especially visible on the word 'yellow' which is show in the image q9/comparison2.png.
on jpeg clear 'steps' are visible, while jpeg2 preserves a better gradient, although it is a bit faded.

jpeg2000 compresses better but the whole world still uses jpeg because it came first and was already
implemented everywhere. Switching to a new format costs time, money and effort and people just don't
want to invest those resources. As a wise person said: 'In our industry's history, the best encoding
solution is not always the standardized nor most popular one. In a capitalist, globalized society,
the dominant codec often serves economic interests rather than being the most technically superior.' (Javi Brines)
