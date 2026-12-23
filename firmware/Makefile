# Statoris saf C öznitelik motoru — yerel derleme, eşdeğerlik ve ayak izi
CC      ?= gcc
CFLAGS  ?= -std=c99 -O2 -Wall -Wextra -Werror -pedantic
BUILD   := build

all: $(BUILD)/stat_cli $(BUILD)/stat_features.o

$(BUILD):
	mkdir -p $(BUILD)

$(BUILD)/stat_features.o: src/stat_features.c src/stat_features.h src/stat_feature_names.h | $(BUILD)
	$(CC) $(CFLAGS) -Isrc -c $< -o $@

$(BUILD)/stat_cli: tests/stat_cli.c $(BUILD)/stat_features.o | $(BUILD)
	$(CC) $(CFLAGS) -D_POSIX_C_SOURCE=199309L -Isrc $^ -o $@ -lm

footprint: $(BUILD)/stat_features.o
	size $(BUILD)/stat_features.o

clean:
	rm -rf $(BUILD)

.PHONY: all footprint clean
