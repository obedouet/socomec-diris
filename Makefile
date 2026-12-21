CFLAGS ?= -O2
LDLIBS += -lmodbus

modbus_read: modbus_read.c
	$(CC) $(CPPFLAGS) $(CFLAGS) $(LDFLAGS) -o $@ $< $(LDLIBS)
