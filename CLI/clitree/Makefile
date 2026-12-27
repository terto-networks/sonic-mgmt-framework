###########################################################################
#
# Copyright 2019 Dell, Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
###########################################################################

.PHONY: install

TOPDIR               := ../..
# TGT_DIR is the directory wher all prepreocssed cli model, actioner and
# renderer scripts and temlates will be dumped. Can be overidden from caller.
TGT_DIR              ?= $(SONIC_CLI_ROOT)/target

# TertoOS overlay: quando TERTOOS_CLI=y a árvore IOS-XR de cli-xml/tertoos/
# substitui os modos enable/configure do upstream como startup view.
TERTOOS_CLI          ?= y

CLI_XML_FILES        := $(shell find $(TOPDIR)/CLI/clitree/cli-xml -maxdepth 1 -name '*.xml' | sort)
CLI_XML_MACRO_FILES  := $(shell find $(TOPDIR)/CLI/clitree/macro -name '*.xml' | sort)
ifeq ($(TERTOOS_CLI),y)
CLI_XML_FILES        += $(shell find $(TOPDIR)/CLI/clitree/cli-xml/tertoos -name '*.xml' | sort)
endif
cli_done             := ${TGT_DIR}/command-tree/.done
cli_guide            := ${TGT_DIR}/command-tree/industry_standard_cli_reference_guide.md

all: $(cli_done)

$(cli_done): $(CLI_XML_FILES) $(CLI_XML_MACRO_FILES)
	mkdir -p ${TGT_DIR}/command-tree ${TGT_DIR}/cli-macro ${TGT_DIR}/render-templates ${TGT_DIR}/scripts
	cp -r cli-xml/include ${TGT_DIR}/command-tree
	cp cli-xml/*.xml ${TGT_DIR}/command-tree
ifeq ($(TERTOOS_CLI),y)
	cp cli-xml/tertoos/*.xml ${TGT_DIR}/command-tree
endif
	cp macro/*.xml ${TGT_DIR}/cli-macro
	(cd scripts;./klish_platform_features_process.sh ../../clicfg ${TGT_DIR})
	python scripts/klish_preproc_cmdtree.py ${TGT_DIR}/command-tree ${TGT_DIR}/cli-macro 6 
	cp ./../actioner/*.py ${TGT_DIR}/.
	cp ../renderer/scripts/*.py ${TGT_DIR}/scripts
	cp -r ../renderer/templates/* ${TGT_DIR}/render-templates
	cp scripts/sonic-clish.xsd ${TGT_DIR}/command-tree
	(cd ${TGT_DIR}/command-tree ; xmllint --noout --schema sonic-clish.xsd ${TGT_DIR}/command-tree/*.xml && \
            xmllint --noout --schema sonic-clish.xsd ${TGT_DIR}/command-tree/include/*.xml) || exit 1
	rm -rf {TGT_DIR}/cli-macro
	rm -rf scripts/*.pyc
	touch $@

clean:
	rm -rf ${TGT_DIR}
	@echo "Clitree Cleaned"

# TertoOS: valida os patterns dos PTYPE regexp como o clish os ancora
# ("^" + pattern + "$", POSIX ERE). Sem dependencia externa (so python3).
.PHONY: test-ptypes
test-ptypes:
	python3 scripts/test_ptype_patterns.py

# TertoOS: auditoria das variaveis de view — todo `exit`/troca de view para uma
# view com ${vars} precisa repassar essas vars no viewid (senao o klish zera e
# o proximo comando grava caminho com segmento vazio, ex.: l2vpn/xconnect//pw).
.PHONY: test-viewvars
test-viewvars:
	python3 scripts/test_view_vars.py

# Comandos liga/desliga cujo leaf tem padrao LIGADO no YANG: o `no` tem de
# gravar o valor explicito (apagar o leaf voltaria ao padrao).
.PHONY: test-default-on
test-default-on:
	python3 scripts/test_default_on_toggles.py

# Guarda do reinicio (tertoos#527): `reboot` no klish so' ensina o
# `reload confirm`, e nenhum ACTION chama um reboot cru do Linux (congela o
# ZX530S/CTC7132).
.PHONY: test-reboot-guard
test-reboot-guard:
	python3 scripts/test_reboot_guard.py

# Filtro `show ... | include/exclude/begin/count` (include/pipe.xml +
# klish_insert_pipe.wrap_text + renderer/scripts/tos_pipe.py).
.PHONY: test-pipe
test-pipe:
	python3 scripts/test_pipe_filter.py

.PHONY: test
test: test-ptypes test-viewvars test-default-on test-pipe test-reboot-guard
