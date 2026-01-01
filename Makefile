ADDON_ID = metadata.jclipcorn
ADDON_FILES = addon.xml LICENSE.txt python resources
VERSION = $(shell grep -oP '<addon[^>]+version="\K[^"]+' addon.xml)
ZIP_NAME = $(ADDON_ID)-$(VERSION).zip

zip:
	rm -rf $(ADDON_ID) $(ADDON_ID)-*.zip || true
	mkdir -p $(ADDON_ID)
	cp -r $(ADDON_FILES) $(ADDON_ID)/
	zip -r $(ZIP_NAME) $(ADDON_ID)
	rm -rf $(ADDON_ID)

install_zip:
	rm -rf $(ADDON_ID) $(ADDON_ID)-*.zip || true
	mkdir -p $(ADDON_ID)
	cp -r $(ADDON_FILES) $(ADDON_ID)/
	zip -r $(ZIP_NAME) $(ADDON_ID)
	rm -rf $(ADDON_ID)
	SSHPASS="libreelec" sshpass -e scp $(ZIP_NAME) 'root@libreelec.fritz.box:/storage/$(ZIP_NAME)'

install_direct:
	SSHPASS="libreelec" sshpass -e ssh "root@libreelec.fritz.box" "rm -rf '/storage/.kodi/addons/metadata.jclipcorn/'"
	SSHPASS="libreelec" sshpass -e ssh "root@libreelec.fritz.box" "mkdir -p '/storage/.kodi/addons/metadata.jclipcorn/'"
	SSHPASS="libreelec" sshpass -e scp -r $(ADDON_FILES) 'root@libreelec.fritz.box:/storage/.kodi/addons/metadata.jclipcorn/'
	SSHPASS="libreelec" sshpass -e ssh "root@libreelec.fritz.box" "shutdown -r now"

logs:
	@SSHPASS="libreelec" sshpass -e ssh "root@libreelec.fritz.box" "cat /storage/.kodi/temp/kodi.log | grep -i jclipcorn"

logs_all:
	@SSHPASS="libreelec" sshpass -e ssh "root@libreelec.fritz.box" "cat /storage/.kodi/temp/kodi.log"

ssh:
	@SSHPASS="libreelec" sshpass -e ssh -t "root@libreelec.fritz.box" "cd '/storage/.kodi/addons/' ; bash --login"

inc_version:
	@OLD_VER=$$(grep -oP '<addon[^>]+version="\K[^"]+' addon.xml); \
	MAJOR=$$(echo $$OLD_VER | cut -d. -f1); \
	MINOR=$$(echo $$OLD_VER | cut -d. -f2); \
	PATCH=$$(echo $$OLD_VER | cut -d. -f3); \
	NEW_PATCH=$$((PATCH + 1)); \
	NEW_VER="$$MAJOR.$$MINOR.$$NEW_PATCH"; \
	sed -i "s/version=\"$$OLD_VER\"/version=\"$$NEW_VER\"/" addon.xml; \
	echo "Version: $$OLD_VER -> $$NEW_VER"

