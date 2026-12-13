/* Optional QNX 8.0 sample producer. Only emits events for this process. */
#include <sys/slog2.h>
#include <time.h>
#include <stdio.h>

int main(void) {
    slog2_buffer_set_config_t config = {0};
    slog2_buffer_t channel;
    config.buffer_set_name = "pulseprobe";
    config.num_buffers = 1;
    config.verbosity_level = SLOG2_INFO;
    config.buffer_config[0].buffer_name = "ticks";
    config.buffer_config[0].num_pages = 2;
    if (slog2_register(&config, &channel, 0) == -1) {
        perror("slog2_register");
        return 1;
    }
    for (int i = 0; i < 40; ++i) {
        int slow = (i == 12 || i == 30);
        struct timespec delay = {0, slow ? 60000000L : 20000000L};
        if (nanosleep(&delay, NULL) == -1) {
            perror("nanosleep");
            return 1;
        }
        if (slog2f(channel, 71, slow ? SLOG2_WARNING : SLOG2_INFO, "seq=%d", i) == -1) {
            perror("slog2f");
            return 1;
        }
    }
    return 0;
}
