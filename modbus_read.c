/*
 * Modbus reader
 * Take register in param
 */

#include <linux/serial.h>
#include <modbus/modbus.h>
#include <modbus/modbus-rtu.h>
#include <stdio.h>
#include <errno.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <stdint.h>

#ifndef MODBUS_RTU_RTS_NONE
#define MODBUS_RTU_RTS_NONE   0
#endif
#ifndef MODBUS_RTU_RTS_UP
#define MODBUS_RTU_RTS_UP     1
#endif
#ifndef MODBUS_RTU_RTS_DOWN
#define MODBUS_RTU_RTS_DOWN   2
#endif

static void usage(const char *program)
{
	fprintf(stderr, "Usage: %s [-d device] [-t timeout_ms] [register]\n", program);
}

int main(int argc, char *argv[])
{
	modbus_t *diris;
	int code = 0;
	char errmsg[255];
	FILE *f_lock;
	char *readin;
	char diris_cmd[12], *diris_reg_str; 
	int diris_reg;

	uint16_t tab_reg[64];
	int i;
	int debug=0;

	uint32_t old_response_timeout_sec;
	uint32_t old_response_timeout_usec;
	const char *serial_port = "/dev/ttyUSB1";
	uint32_t response_timeout_ms = 500;
	char *register_arg = NULL;
	int opt;

	while ((opt = getopt(argc, argv, "d:t:h")) != -1)
	{
		switch (opt)
		{
			case 'd':
				serial_port = optarg;
				break;
			case 't':
			{
				char *end;
				unsigned long value;

				errno = 0;
				value = strtoul(optarg, &end, 10);
				if (errno != 0 || end == optarg || *end != '\0' ||
					value == 0 || value > UINT32_MAX || optarg[0] == '-')
				{
					fprintf(stderr, "ERROR: Invalid timeout: %s\n", optarg);
					usage(argv[0]);
					return 1;
				}
				response_timeout_ms = (uint32_t)value;
				break;
			}
			case 'h':
				usage(argv[0]);
				return 0;
			default:
				usage(argv[0]);
				return 1;
		}
	}

	if (optind < argc)
	{
		if (argc - optind != 1)
		{
			usage(argv[0]);
			return 1;
		}
		register_arg = argv[optind];
	}

	if (getenv("DEBUG")!=NULL)
	{
		debug=1;
	}

	/* Lock file */
	if (debug) fprintf(stderr, "DEBUG: opening lock\n");
	srandom(time(NULL));
	i=0;
	f_lock=fopen("/var/run/modbus.lck","r");
	while (i < 4 && f_lock != NULL)
	{
		/* Loop until lock is free */
		fclose(f_lock);
		if (debug) fprintf(stderr, "DEBUG: lock found, sleeping\n");
		usleep(500000*random()%10);
		i++;
		if (debug) fprintf(stderr, "DEBUG: re-opening lock\n");
		f_lock=fopen("/var/run/modbus.lck","r");
	}
	if (i==4) 
	{
		/* 4 tries=cancel */ 
		fprintf(stderr, "ERROR: Lock timeout\n");
		exit(1);
	}

	/* Lock is available */
	if (f_lock == NULL)
	{
		if (debug) fprintf(stderr, "DEBUG: creating lock\n");
		f_lock=fopen("/var/run/modbus.lck","a");
		if (f_lock == NULL)
		{
			fprintf(stderr, "ERROR: Unable to create lock: %s\n", strerror(errno));
			exit(1);
		}
		fputs("modbus",f_lock);
		fclose(f_lock);
	}

	/* Open Serial Device */
	if (debug) fprintf(stderr, "DEBUG: open serial dev\n");
	diris=modbus_new_rtu(serial_port, 9600, 'O', 8, 1);
	if (diris == NULL) {
	    fprintf(stderr, "ERROR: Unable to create the libmodbus context\n");
	    unlink("/var/run/modbus.lck");
	    exit(1);
	}

	/* Save original timeout */
    modbus_get_response_timeout(diris, &old_response_timeout_sec, &old_response_timeout_usec);

	/* Set Timeout */
	if (debug) fprintf(stderr, "DEBUG: set timeout\n");
	if (modbus_set_response_timeout(diris, response_timeout_ms / 1000,
		(response_timeout_ms % 1000) * 1000) == -1 ||
		modbus_set_byte_timeout(diris, 0, 0) == -1)
	{
		fprintf(stderr, "ERROR: Unable to set timeout: %s\n", modbus_strerror(errno));
		modbus_free(diris);
		unlink("/var/run/modbus.lck");
		exit(1);
	}

	/* Informational purpose */
	if (debug)
	{
		code=modbus_rtu_get_serial_mode(diris);
		fprintf(stderr, "DEBUG: Serial Mode: %d ", code);
		if (code==MODBUS_RTU_RS485) fprintf(stderr, "(RS485)\n");
		if (code==MODBUS_RTU_RS232) fprintf(stderr, "(RS232)\n");
	}

	/* UNSUPPORTED ON USB DEVICES */
	//code=modbus_rtu_set_serial_mode(diris, MODBUS_RTU_RS485);
	if(code <0)
	{
		fprintf(stderr,"ERROR: Set serial mode error code: %d\n",errno);
		perror(errmsg);
		fprintf(stderr,"ERROR: Set serial mode error msg: %s\n",errmsg);
	    unlink("/var/run/modbus.lck");
		exit(1);
	}

	/* Prepare to connect to Slave */
	if (debug) fprintf(stderr, "DEBUG: set slave mode\n");
	code=modbus_set_slave(diris, 5);
	if(code <0)
	{
		perror(errmsg);
		fprintf(stderr,"ERROR: Set slave error: %s\n",errmsg);
	    unlink("/var/run/modbus.lck");
		exit(1);
	}

	/* Change RTS Mode - UNSUPPORTED */
	//modbus_rtu_set_rts(diris, MODBUS_RTU_RTS_UP);

	/* Initiate connect (nothing to do in serial mode) */
	if (modbus_connect(diris) == -1) {
	    fprintf(stderr, "ERROR: Connection failed: %s\n", modbus_strerror(errno));
	    modbus_free(diris);
	    unlink("/var/run/modbus.lck");
	    return -1;
	}
	if (debug) {fprintf(stderr, "DEBUG: Connection OK\n");}

	if (register_arg != NULL)
	{
		/* Do the read */
		if (debug) { fprintf(stderr,"DEBUG: Reading %s\n", register_arg); }
		/* int modbus_read_registers(modbus_t *ctx, int addr, int nb, uint16_t *dest); */
		code = modbus_read_registers(diris, atoi(register_arg), 2, tab_reg);
		if (code < 0) {
			fprintf(stderr, "ERROR: %s\n", modbus_strerror(errno));
			modbus_close(diris);
			modbus_free(diris);
			unlink("/var/run/modbus.lck");
			exit(1);
		}
		else if (code==2)
		{
			printf("%d\n", tab_reg[1]);
		}
		else
		{
			fprintf(stderr, "UNKNOWN: code=%d, value=%d\n", code, tab_reg[1]);
			if (debug)
			{
				/* Display Value returned */
				for (i=0; i < code; i++) {
					fprintf(stderr, "DEBUG: reg[%d]=%d (0x%X)\n", i, tab_reg[i], tab_reg[i]);
				}
			}
		}
	}
	else
	{
		/* Read from stdin */
		if (debug) fprintf(stderr, "DEBUG: read from stdin\n");
		readin=fgets(diris_cmd, 8, stdin);
		while (readin!=NULL)
		{
			if (debug) fprintf(stderr, "DEBUG: I've read from stdin: %s\n", diris_cmd);
			diris_reg=strtol(diris_cmd, &diris_reg_str, 10);
			if (diris_reg_str!=diris_cmd)
			{
				if (debug) { fprintf(stderr,"DEBUG: Reading %d\n", diris_reg); }
				code = modbus_read_registers(diris, diris_reg, 2, tab_reg);
				if (code < 0) {
					fprintf(stderr, "ERROR: %s (register=%d)\n", modbus_strerror(errno), diris_reg);
					/*modbus_close(diris);
					modbus_free(diris);
					unlink("/var/run/modbus.lck");
					exit(1);*/
				}
				else if (code==2)
				{
					/* We have a response */
					printf("%d:%d\n", diris_reg, tab_reg[1]);
				}
				else
				{
					/* Unknown response */
					fprintf(stderr, "UNKNOWN: code=%d, value=%d\n", code, tab_reg[1]);
				}
			}
			readin=fgets(diris_cmd, 8, stdin);
		}
	}
	

	/*printf("Reset IMax\n");
	 *code=modbus_write_register(diris, 1024, 1);
	 *if (code == -1)
	 *{
	  *   fprintf(stderr, "%s\n", modbus_strerror(errno));
	 *	modbus_close(diris);
	 *	modbus_free(diris);
	  *   return -1;
	 *}
 	 */

	/* Close */
	if (debug) fprintf(stderr, "DEBUG: closing\n");
	modbus_close(diris);
	modbus_free(diris);
	unlink("/var/run/modbus.lck");
	exit(0);
}
