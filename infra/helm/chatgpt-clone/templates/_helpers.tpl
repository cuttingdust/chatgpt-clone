{{/*
Expand the name of the chart.
*/}}
{{- define "chatgpt-clone.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "chatgpt-clone.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{- define "chatgpt-clone.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "chatgpt-clone.labels" -}}
helm.sh/chart: {{ include "chatgpt-clone.chart" . }}
{{ include "chatgpt-clone.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "chatgpt-clone.selectorLabels" -}}
app.kubernetes.io/name: {{ include "chatgpt-clone.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{- define "chatgpt-clone.backend.selectorLabels" -}}
{{ include "chatgpt-clone.selectorLabels" . }}
app.kubernetes.io/component: backend
{{- end }}

{{- define "chatgpt-clone.frontend.selectorLabels" -}}
{{ include "chatgpt-clone.selectorLabels" . }}
app.kubernetes.io/component: frontend
{{- end }}

{{- define "chatgpt-clone.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "chatgpt-clone.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

{{- define "chatgpt-clone.secretsName" -}}
{{- include "chatgpt-clone.fullname" . }}-secrets
{{- end }}

{{- define "chatgpt-clone.ingress.annotations" -}}
{{- $ann := dict -}}
{{- if .Values.waf.enabled }}
{{- if .Values.waf.modsecurity }}
{{- $_ := set $ann "nginx.ingress.kubernetes.io/enable-modsecurity" "true" -}}
{{- end }}
{{- if .Values.waf.owaspCoreRules }}
{{- $_ := set $ann "nginx.ingress.kubernetes.io/enable-owasp-core-rules" "true" -}}
{{- end }}
{{- range $k, $v := .Values.waf.annotations }}
{{- $_ := set $ann $k $v -}}
{{- end }}
{{- end }}
{{- range $k, $v := .Values.ingress.annotations }}
{{- $_ := set $ann $k $v -}}
{{- end }}
{{- toYaml $ann }}
{{- end }}

{{- define "chatgpt-clone.backend.podSpec" -}}
serviceAccountName: {{ include "chatgpt-clone.serviceAccountName" . }}
containers:
  - name: backend
    image: "{{ .Values.backend.image.repository }}:{{ .Values.backend.image.tag }}"
    imagePullPolicy: {{ .Values.backend.image.pullPolicy }}
    ports:
      - name: http
        containerPort: 8000
        protocol: TCP
    envFrom:
      - configMapRef:
          name: {{ include "chatgpt-clone.fullname" . }}-backend
      - secretRef:
          name: {{ include "chatgpt-clone.secretsName" . }}
    livenessProbe:
      httpGet:
        path: /health/live
        port: http
      initialDelaySeconds: 15
      periodSeconds: 15
      timeoutSeconds: 5
    readinessProbe:
      httpGet:
        path: /health/ready
        port: http
      initialDelaySeconds: 10
      periodSeconds: 10
      timeoutSeconds: 5
    resources:
      {{- toYaml .Values.backend.resources | nindent 6 }}
{{- end }}

{{- define "chatgpt-clone.frontend.podSpec" -}}
serviceAccountName: {{ include "chatgpt-clone.serviceAccountName" . }}
containers:
  - name: frontend
    image: "{{ .Values.frontend.image.repository }}:{{ .Values.frontend.image.tag }}"
    imagePullPolicy: {{ .Values.frontend.image.pullPolicy }}
    ports:
      - name: http
        containerPort: 3000
        protocol: TCP
    envFrom:
      - configMapRef:
          name: {{ include "chatgpt-clone.fullname" . }}-frontend
    livenessProbe:
      httpGet:
        path: /
        port: http
      initialDelaySeconds: 20
      periodSeconds: 20
      timeoutSeconds: 5
    readinessProbe:
      httpGet:
        path: /
        port: http
      initialDelaySeconds: 10
      periodSeconds: 10
      timeoutSeconds: 5
    resources:
      {{- toYaml .Values.frontend.resources | nindent 6 }}
{{- end }}

{{- define "chatgpt-clone.rollouts.backend.strategy" -}}
{{- if eq .Values.rollouts.strategy "blueGreen" }}
blueGreen:
  activeService: {{ include "chatgpt-clone.fullname" . }}-backend-active
  previewService: {{ include "chatgpt-clone.fullname" . }}-backend-preview
  autoPromotionEnabled: {{ .Values.rollouts.blueGreen.autoPromotionEnabled }}
  scaleDownDelaySeconds: {{ .Values.rollouts.blueGreen.scaleDownDelaySeconds }}
  previewReplicaCount: {{ .Values.rollouts.blueGreen.previewReplicaCount }}
{{- else }}
canary:
  canaryService: {{ include "chatgpt-clone.fullname" . }}-backend-canary
  stableService: {{ include "chatgpt-clone.fullname" . }}-backend-stable
  {{- if and .Values.ingress.enabled (eq .Values.rollouts.trafficRouting "nginx") }}
  trafficRouting:
    nginx:
      stableIngress: {{ include "chatgpt-clone.fullname" . }}
  {{- end }}
  steps:
    {{- toYaml .Values.rollouts.canary.steps | nindent 4 }}
{{- end }}
{{- end }}

{{- define "chatgpt-clone.rollouts.frontend.strategy" -}}
{{- if eq .Values.rollouts.strategy "blueGreen" }}
blueGreen:
  activeService: {{ include "chatgpt-clone.fullname" . }}-frontend-active
  previewService: {{ include "chatgpt-clone.fullname" . }}-frontend-preview
  autoPromotionEnabled: {{ .Values.rollouts.blueGreen.autoPromotionEnabled }}
  scaleDownDelaySeconds: {{ .Values.rollouts.blueGreen.scaleDownDelaySeconds }}
  previewReplicaCount: {{ .Values.rollouts.blueGreen.previewReplicaCount }}
{{- else }}
canary:
  canaryService: {{ include "chatgpt-clone.fullname" . }}-frontend-canary
  stableService: {{ include "chatgpt-clone.fullname" . }}-frontend-stable
  {{- if and .Values.ingress.enabled (eq .Values.rollouts.trafficRouting "nginx") }}
  trafficRouting:
    nginx:
      stableIngress: {{ include "chatgpt-clone.fullname" . }}
  {{- end }}
  steps:
    {{- toYaml .Values.rollouts.canary.steps | nindent 4 }}
{{- end }}
{{- end }}
