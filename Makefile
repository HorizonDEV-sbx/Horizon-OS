# Horizon OS — entry point della build.
# Funziona su qualsiasi host con Docker (anche macOS Apple Silicon: il container è linux/amd64 emulato).

IMAGE    := horizon-os-builder
VOLUME   := horizon-os-work
PLATFORM := linux/amd64
RUN      := docker run --rm --privileged --platform $(PLATFORM) \
            -v "$(CURDIR)":/src -v $(VOLUME):/work $(IMAGE)

.PHONY: emulation firmware builder iso iso-clean stage shell update-key update-test test-uefi test-sb test-bios test-desktop test-splash test-unit clean

HOST_ARCH := $(shell uname -m)

builder: emulation
	docker build --platform $(PLATFORM) -t $(IMAGE) build/

# Su host Apple Silicon Docker Desktop emula amd64 con Rosetta, che non implementa alcune
# syscall usate dal tar di Ubuntu 26.04 ("Function not implemented"). Disattiviamo il gestore
# binfmt di Rosetta nella VM di Docker così subentra QEMU. Temporaneo: si annulla riavviando Docker.
emulation:
ifeq ($(HOST_ARCH),arm64)
	@docker run --rm --privileged --platform linux/arm64 ubuntu:26.04 sh -c '\
	  B=/proc/sys/fs/binfmt_misc; mountpoint -q $$B || mount -t binfmt_misc binfmt_misc $$B; \
	  for h in rosetta rosetta-wrapper; do [ -e $$B/$$h ] && echo 0 > $$B/$$h; done; \
	  [ -e $$B/x86_64 ] || { echo "manca il gestore QEMU x86_64 in Docker" >&2; exit 1; }'
	@echo "[horizon] emulazione amd64: QEMU (Rosetta disattivato fino al riavvio di Docker)"
endif

iso: builder            ## build incrementale (riusa il chroot)
	$(RUN)

iso-clean: builder      ## build da zero
	docker run --rm --privileged --platform $(PLATFORM) -e CLEAN=1 \
	  -v "$(CURDIR)":/src -v $(VOLUME):/work $(IMAGE)

stage: builder          ## es: make stage FROM=90 TO=95
	$(RUN) $(FROM) $(TO)

update-key: builder     ## crea la chiave di firma degli aggiornamenti (una volta sola; keys/ NON va in git)
	@mkdir -p keys config/keys
	docker run --rm --platform $(PLATFORM) --entrypoint sh -v "$(CURDIR)":/src $(IMAGE) -c '\
	  [ -f /src/keys/horizon-update.key ] || openssl genpkey -algorithm ed25519 -out /src/keys/horizon-update.key; \
	  chmod 600 /src/keys/horizon-update.key; \
	  openssl pkey -in /src/keys/horizon-update.key -pubout -out /src/config/keys/horizon-update.pub'
	@echo "[horizon] chiave privata: keys/horizon-update.key (fanne una copia di sicurezza)"

update-test: builder    ## ISO di aggiornamento di prova, es: make update-test VERSION=0.2.1-test
	docker run --rm --privileged --platform $(PLATFORM) -e VERSION_OVERRIDE=$(VERSION) \
	  -v "$(CURDIR)":/src -v $(VOLUME):/work $(IMAGE) 85 97

shell: builder
	docker run --rm -it --privileged --platform $(PLATFORM) --entrypoint bash \
	  -v "$(CURDIR)":/src -v $(VOLUME):/work $(IMAGE)

firmware: builder       ## copia OVMF (con chiavi Microsoft per Secure Boot) da Ubuntu
	mkdir -p tests/firmware
	docker run --rm --platform $(PLATFORM) --entrypoint sh -v "$(CURDIR)/tests/firmware":/fw $(IMAGE) \
	  -c 'cp /usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/OVMF/OVMF_VARS_4M.fd \
	         /usr/share/OVMF/OVMF_CODE_4M.secboot.fd /usr/share/OVMF/OVMF_VARS_4M.ms.fd /fw/'

test-uefi:              ## avvio UEFI senza Secure Boot
	python3 tests/qemu-boot.py --mode uefi

test-sb:                ## avvio UEFI con Secure Boot attivo (chiavi Microsoft)
	python3 tests/qemu-boot.py --mode sb

test-desktop:           ## UEFI + Plasma: misura RAM a riposo (obiettivo <= 700 MiB) e screenshot
	python3 tests/qemu-boot.py --mode uefi --desktop

test-splash:            ## screenshot di GRUB, Plymouth e desktop con la voce predefinita
	python3 tests/qemu-boot.py --mode uefi --splash 150 --mem 8192

test-bios:
	python3 tests/qemu-boot.py --mode bios

test-unit:              ## test unitari (Neo Diagnostics, profili Neo, aggiornamenti)
	for t in tests/test_*.py; do python3 $$t || exit 1; done

clean:
	docker volume rm -f $(VOLUME); rm -rf out/*
