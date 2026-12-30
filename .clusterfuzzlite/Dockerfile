FROM gcr.io/oss-fuzz-base/base-builder-python:latest@sha256:f0a6fbb1425d5b59cbcbb8ac3e0413e072d6a6a320bd81c5233fd2c79287aa8b

RUN git clone --depth 1 https://github.com/wickedyoda/WickedYodaDiscordBot.git "$SRC/bot"

WORKDIR $SRC/bot

COPY build.sh $SRC/
