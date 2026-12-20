# videoLabs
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


# Practice 1 of Video Encoding
## Questions:
1) FastAPI + Docker
Start a project called practice1 (continue from your S1 repo)
Create an API with FastAPI (recommended) or any framework you like
Add a GET /health endpoint that returns {"status": "ok"}
Write a Dockerfile and run the API inside a container
Deliver: screenshot of /docs served from the container

2) FFmpeg in its own container
Create a container whose only job is running FFmpeg (official image or your own)
Bonus: a multi-stage Dockerfile that compiles FFmpeg with the libraries from S1, exercise 1
Deliver: Dockerfile + output of docker run … ffmpeg -version

3) Migrate S1
Move your S1 code into a clean structure: app/ (API), services/ (your classes), tests/
No copy-paste of one huge file: split it into modules that make sense. The AI can help, but you decide the structure
Your S1 tests must keep passing
Deliver: repo structure + S1 tests passing

4) Four endpoints
POST /color/rgb-to-yuv → JSON in, JSON out
POST /image/resize → upload an image, get the resized image back
POST /image/chroma → upload an image, choose 4:4:4 / 4:2:2 / 4:2:0, get it back
POST /jpeg/encode → your mini-JPEG: returns the size and the PSNR
Deliver: screenshot of each endpoint working in /docs

5) docker-compose
Use docker-compose to launch both containers and make them interact: the API calls the FFmpeg container
How they talk is your decision. Recommended: a shared volume. Also valid: a tiny HTTP server in the FFmpeg container, a queue…
Justify your choice in one paragraph, written by you, without AI
Deliver: docker compose up working + the paragraph

6) POST /battle
Your JPEG vs JPEG2000 battle from S1 (exercise 9), now as a service
Input: an image + a target file size. Output: JSON with PSNR and SSIM of each codec
You can use AI. Save every prompt in PROMPTS.md, plus what you had to fix by hand
Deliver: endpoint working + PROMPTS.md

7) Tests
Let the AI generate tests for every endpoint (FastAPI TestClient)
Make them run inside Docker: docker compose run api pytest
Coverage ≥ 70% with pytest-cov
Deliver: coverage screenshot + one AI test that was wrong and how you fixed it

8) README + architecture
Ask the AI to generate a Mermaid architecture diagram from your code
Check it: does it match what you really built? Fix it if not
README: what it does, how to run it, curl examples for each endpoint
Deliver: README that a mate could follow from scratch

9) AI review: your infrastructure
Give your Dockerfiles and compose file to an AI and ask for a review: image size, running as root, layer caching, secrets…
Measure your image size before and after (docker images)
AI_REVIEW.md: suggestion → accepted / rejected → why
Rejecting a bad suggestion with a good reason scores more than accepting everything.

10) AI as attacker
Ask an AI to find ways to break your API: huge files, corrupt images, ../../etc/passwd as a file name, 100 requests at once…
Try every attack for real. Fix the ones that work
AI_ATTACKS.md: attack → did it work? → fix (link to the commit)
The best attack that you find AND fix gets extra points.


# Seminar 2 of Video Encoding
## Questions:
1) Give the AI some context
Write an AI_CONTEXT.md (or CLAUDE.md / AGENTS.md) for your repo: architecture, conventions, how you call FFmpeg, how you test
Set up an AI coding agent of your choice on your repo and feed it this file
Give the agent the same task with and without the context file. What changes?

2) Resolution
Create an endpoint to change the resolution of Big Buck Bunny (FFmpeg in the backend)
Free interpretation: output as you want

3) Chroma subsampling
Create an endpoint to change the chroma subsampling of a video
Compare file sizes: 4:4:4 vs 4:2:2 vs 4:2:0

4) Video info
Create an endpoint that reads a video and returns at least 5 relevant data
Use ffprobe with JSON output: codec, profile/level, bitrate, fps, pix_fmt, duration…

5) The BBB container
Cut BBB into a 20 seconds video
Export its audio as AAC mono, as MP3 stereo with a lower bitrate, and as AC3
Package the video + the 3 audio tracks in a single .mp4 with FFmpeg

6) Track counter
Create an endpoint that reads an MP4 and says how many tracks it contains
And the type and codec of each track

7) Macroblocks & motion vectors
Create an endpoint that outputs a video showing the macroblocks and the motion vectors
Warning: the AI will probably get this one wrong. Verify everything

8) YUV histogram
Create an endpoint that outputs a video showing the YUV histogram
Hint: FFmpeg histogram filter

9) GOP explorer
Create an endpoint that returns the frame type sequence (I / P / B) and the size of each frame
Encode BBB with different -g and -bf values and compare
Explain what you see in one paragraph, written by you, without AI

# Practice 2 of Video Encoding
1) Level up your agent
Start from your agent setup in S2
Improve it: a better AI_CONTEXT.md, project rules, reusable prompts or commands…
Give it a first real task and let it complete it

2) Codec converter
Create an endpoint to convert any input video into VP8, VP9, H.265 and AV1
Let your agent build it. You review it

3) Codec Wars
Encode BBB (20s) with the 4 codecs at the same bitrate
Measure: encoding time, file size and quality with VMAF (FFmpeg libvmaf)
Table + chart. Then the analysis, written by you, without AI: when is AV1 worth it?

4) Encoding ladder
Create an endpoint that generates an encoding ladder (e.g. 1080p, 720p, 480p, 360p) with bitrates you choose
Reuse your previous methods (inheritance, composition…), don't repeat code
Justify your ladder: why those resolutions and bitrates?

5) Stream it
Package your ladder as HLS or DASH (master playlist / MPD)
Play it in a web player and show the quality switching between renditions

6) GUI
Build a frontend for your monster API, with AI: any language, tool or framework
Upload a video, choose codec or ladder, see the progress, play the result
A cool website is also accepted: be creative!
