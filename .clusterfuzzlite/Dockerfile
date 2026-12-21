FROM gcr.io/oss-fuzz-base/base-builder-python:latest@sha256:4b1ece46fb65c8cf16b8bcb5231bdc7b07f81f842efe9cc3fa9f451501b8e5d6

RUN git clone --depth 1 https://github.com/wickedyoda/WickedYodaDiscordBot.git "$SRC/bot"

WORKDIR $SRC/bot

COPY build.sh $SRC/
