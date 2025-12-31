
zip:
	zip -r metadata.jclipcorn.zip . -x ".git/*" -x "*.pyc" -x "__pycache__/*"

install:
	SSHPASS="libreelec" sshpass -e ssh "root@libreelec.fritz.box" "mkdir -p  '/storage/.kodi/addons/metadata.jclipcorn/'"
	SSHPASS="libreelec" sshpass -e ssh "root@libreelec.fritz.box" "rm    -rf '/storage/.kodi/addons/metadata.jclipcorn/'"
	SSHPASS="libreelec" sshpass -e ssh "root@libreelec.fritz.box" "mkdir -p  '/storage/.kodi/addons/metadata.jclipcorn/'"
	SSHPASS="libreelec" sshpass -e scp -r . 'root@libreelec.fritz.box:/storage/.kodi/addons/metadata.jclipcorn/'
	SSHPASS="libreelec" sshpass -e ssh "root@libreelec.fritz.box" "shutdown -r now"

