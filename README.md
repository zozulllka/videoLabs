### videoLabs

# Seminar 1 of Video Encoding

## Questions:

1) Install FFmpeg
Install the latest FFmpeg on your laptop: compile it from source, use a static build, or run it in Docker
Run ffmpeg -version and ffmpeg -codecs and upload the screenshots
Bonus: compile it yourself with libx264, libx265, libsvtav1/libaom and libopenjpeg enabled
If you don't finish, run history and upload the screenshots to prove you tried

2) RGB ↔ YUV
Start a script called first_seminar.py
Create a class (e.g. ColorTranslator) with the methods rgb_to_yuv() and yuv_to_rgb() (use BT.601)
Input as you want: hardcoded values, a text file, the command line… feel free
Round trip: RGB → YUV → RGB. Do you get exactly the same values? If not, why not?

3) The chroma lie
With FFmpeg, export the same image in 4:4:4, 4:2:2, 4:2:0 and 4:1:1 (-pix_fmt yuv444p, yuv422p, yuv420p, yuv411p). Compare the file sizes
Experiment: blur only the chroma (U, V) heavily. Then blur only the luma (Y). Which one do you notice?
Hint: FFmpeg extractplanes / mergeplanes, or do it in Python
Explain in 2-3 lines why JPEG and every video codec do this

4) Resize with FFmpeg
Use FFmpeg to resize an image to lower resolutions (e.g. 1/2, 1/4, 1/8)
Create a method in your class to automate it (call FFmpeg from Python with subprocess)
Which scaling algorithm does FFmpeg use by default? Try another one with -sws_flags and compare

5) Zigzag
Create a method zigzag() that reads an 8x8 matrix in zigzag (serpentine) order and returns a list of 64 values
And inverse_zigzag(): back from the list to the 8x8 matrix
Why this order? One line is enough
Careful: zigzag is applied to the DCT coefficients, NOT to the bytes of the .jpg file!

6) DCT + quantization
Create a class that encodes and decodes an 8x8 block with the DCT (DCT-II and its inverse)
Libraries allowed (scipy), or write it yourself for extra points
Add quantization with the standard JPEG luminance table and a quality factor (1-100)
Show what happens to the high-frequency coefficients when the quality goes down

7) Run-length encoding
Create a method that applies run-length encoding to a series of values (e.g. the output of your zigzag)
And the decoder: back to the original series
Bonus: Huffman coding of the RLE output

8) Mini-JPEG vs FFmpeg
Glue everything: grayscale image (or the Y channel) → 8x8 blocks → DCT → quantization → zigzag → RLE. Then decode it back to an image
For 3 quality factors, report the "compressed" size (RLE symbols or bytes) and the PSNR against the original
Compare with FFmpeg: ffmpeg -i img.png -q:v N out.jpg
Use FFmpeg to get the b/w version with the hardest compression you can. Comment the results
Your JPEG will lose against FFmpeg. That's fine. It must WORK.

9) DWT: JPEG vs JPEG2000 battle
Create a class that encodes and decodes with the DWT (PyWavelets allowed). Show the subbands LL, LH, HL, HH
Battle: with FFmpeg, compress the same image to JPEG and to JPEG2000 at the same (small) file size
Compare PSNR / SSIM (FFmpeg psnr and ssim filters) and the artifacts: blocking vs ringing/blur. Screenshots!
One paragraph: if JPEG2000 wins… why is the whole world still using JPEG?

10) AI code review (AI allowed, only here!)
Give your repo to an AI (ChatGPT, Claude, Copilot…) and ask for: (a) a code review, (b) unit tests for each class and method
Deliver AI_REVIEW.md with the prompts you used and a table: suggestion → accepted / rejected → why
The tests must run (pytest). If a test fails, whose fault is it: yours or the AI's?
Rejecting a bad suggestion with a good reason scores more than accepting everything.
