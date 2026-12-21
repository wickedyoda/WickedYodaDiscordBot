FROM gcr.io/oss-fuzz-base/base-builder-python:latest@sha256:0a99205a0f4be030a6fe64ac4f698156cd34a61f763acb195f9f410dfe254cff

RUN git clone --depth 1 https://github.com/wickedyoda/WickedYodaDiscordBot.git "$SRC/bot"

WORKDIR $SRC/bot

COPY build.sh $SRC/
