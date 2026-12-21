#include <modbus/modbus.h>
#include <modbus/modbus-rtu.h>
#include <stdio.h>
#include <errno.h>
#include <stdlib.h>

int main(int argc, char *argv[])
{
	modbus_t *diris;
	int code;
	char errmsg[255];

	uint16_t tab_reg[64];
	int i;
	int debug=0;

	if (argc==1)
	{
		fprintf(stderr,"Usage: %s <reg>\n", argv[0]);
		exit(1);
	}

	/* Open Serial Device */
	diris=modbus_new_rtu("/dev/ttyUSB0", 9600, 'O', 8, 1);
	if (diris == NULL) {
	    fprintf(stderr, "Unable to create the libmodbus context\n");
	    return -1;
	}

	/* Prepare to connect to Slave */
	code=modbus_set_slave(diris, 5);
	if(code <0)
	{
		perror(errmsg);
		fprintf(stderr,"Set slave error: %s\n",errmsg);
	}

	if (debug)
		modbus_set_debug(diris, 1);

	if (debug)
	{
		/* Check Serial Mode */
		code=modbus_rtu_get_serial_mode(diris);
		if (code=MODBUS_RTU_RS485)
		{
			printf("Mode: RS485\n");
		}
		else
		{
			printf("Mode: RS232\n");
		}
	}

	if (debug)
	{
		/* Check RTS Mode */
		code=modbus_rtu_get_rts(diris);
		switch(code)
		{
			case MODBUS_RTU_RTS_NONE:
			printf("RTS: None\n");
			break;
			case MODBUS_RTU_RTS_UP:
			printf("RTS: Up\n");
			break;
			case MODBUS_RTU_RTS_DOWN:
			printf("RTS: Down\n");
			break;
			default:
			printf("RTS: Unknown\n");
		}
		printf("RTS: %d\n", code);
	}

	/* Change RTS Mode */
	modbus_rtu_set_rts(diris, MODBUS_RTU_RTS_UP);

	if (debug)
	{
		code=modbus_rtu_get_rts(diris);
		switch(code)
		{
			case MODBUS_RTU_RTS_NONE:
			printf("RTS: None\n");
			break;
			case MODBUS_RTU_RTS_UP:
			printf("RTS: Up\n");
			break;
			case MODBUS_RTU_RTS_DOWN:
			printf("RTS: Down\n");
			break;
			default:
			printf("RTS: Unknown\n");
		}
		printf("RTS: %d\n", code);
	}

	/* Initiate connect (nothing to do in serial mode) */
	if (modbus_connect(diris) == -1) {
	    fprintf(stderr, "Connection failed: %s\n", modbus_strerror(errno));
	    modbus_free(diris);
	    return -1;
	}
	if (debug) {printf("Connect OK\n");}
	

	/* Do the read */
	printf("Reading %s\n", argv[1]);
	/* int modbus_read_registers(modbus_t *ctx, int addr, int nb, uint16_t *dest); */
	code = modbus_read_registers(diris, atoi(argv[1]), 2, tab_reg);
	if (code == -1) {
	    fprintf(stderr, "%s\n", modbus_strerror(errno));
		modbus_close(diris);
		modbus_free(diris);
	    return -1;
	}

	/* Display Value returned */
	for (i=0; i < code; i++) {
	    printf("reg[%d]=%d (0x%X)\n", i, tab_reg[i], tab_reg[i]);
	}

	/*printf("Reset IMax\n");
	code=modbus_write_register(diris, 1024, 1);
	if (code == -1)
	{
	    fprintf(stderr, "%s\n", modbus_strerror(errno));
		modbus_close(diris);
		modbus_free(diris);
	    return -1;
	}*/

	/* Close */
	modbus_close(diris);
	modbus_free(diris);
	return 0;
}
