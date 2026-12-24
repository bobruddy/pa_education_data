pipeline {
    agent { label 'education' }
    options {
        disableConcurrentBuilds(abortPrevious: true)
    }
    triggers {
        // After production pde-refined H 7. Timer republishes the site; it does not refresh pde-data.
        cron('H 9 * * *')
    }
    parameters {
        booleanParam(
            name: 'FORCE_DATA_REFRESH',
            defaultValue: false,
            description: 'Rebuild the data image and run refine/personnel/check even when data code is unchanged'
        )
    }
    stages {
        stage('decide') {
            steps {
                script {
                    def timed = !currentBuild.getBuildCauses('hudson.triggers.TimerTrigger$TimerTriggerCause').isEmpty()
                    def forced = params.FORCE_DATA_REFRESH
                    def changed = sh(script: 'chmod +x scripts/data-code-changed.sh scripts/refresh-data.sh scripts/docker09-data.sh scripts/docker09.sh; scripts/data-code-changed.sh', returnStatus: true) == 0
                    env.TIMED_BUILD = timed ? '1' : '0'
                    // Timer builds no longer refresh this repo's pde-data copy.
                    env.DO_DATA_REFRESH = (!timed && (forced || changed)) ? '1' : '0'
                    env.DO_SITE_BUILD = '1'
                    echo "timed=${timed} forced=${forced} dataCodeChanged=${changed} DO_DATA_REFRESH=${env.DO_DATA_REFRESH} DO_SITE_BUILD=${env.DO_SITE_BUILD}"
                }
            }
        }
        stage('test') {
            steps {
                sh '''
                    set -eu
                    python3 -m venv .venv
                    .venv/bin/pip install -e '.[dev]'
                    .venv/bin/pytest tests/ -q
                '''
            }
        }
        stage('data') {
            when {
                environment name: 'DO_DATA_REFRESH', value: '1'
            }
            steps {
                sh '''
                    set -eu
                    tag=$(git rev-parse HEAD)
                    image="192.168.150.59:443/pde-data:${tag}"
                    docker build -f Dockerfile.data --build-arg PDE_GIT_SHA="$tag" -t "$image" .
                    docker push "$image"
                    scripts/docker09-data.sh "$tag"
                    scripts/refresh-data.sh
                '''
            }
        }
        stage('publish') {
            when {
                environment name: 'DO_SITE_BUILD', value: '1'
            }
            steps {
                script {
                    def daily = env.TIMED_BUILD == '1' ? ' --daily' : ''
                    def gate = sh(
                        script: """
                            set -eu
                            export PDE_REFINED_URL=http://192.168.10.116:8094/refined
                            export PDE_REFINED_STATUS_URL=http://192.168.10.116:8094/status.json
                            .venv/bin/python scripts/require_refined_ready.py --idle-wait${daily}
                        """,
                        returnStatus: true
                    )
                    if (gate != 0) {
                        if (env.TIMED_BUILD == '1') {
                            echo "today's production check is not ready; leave the previous UAT image"
                            env.DO_SITE_BUILD = '0'
                            return
                        }
                        error "production refined snapshot is not ready for publish"
                    }
                    sh '''
                        set -eu
                        export PDE_REFINED_URL=http://192.168.10.116:8094/refined
                        export PDE_REFINED_STATUS_URL=http://192.168.10.116:8094/status.json
                        .venv/bin/python -m pa_edu.publish
                        .venv/bin/python scripts/require_refined_ready.py --after-copy
                    '''
                }
            }
        }
        stage('image') {
            when {
                environment name: 'DO_SITE_BUILD', value: '1'
            }
            steps {
                sh '''
                    set -eu
                    tag=$(git rev-parse HEAD)
                    image="192.168.150.59:443/pdenumbers:${tag}"
                    docker build -t "$image" -t "192.168.150.59:443/pdenumbers:latest" .
                    docker push "$image"
                    docker push "192.168.150.59:443/pdenumbers:latest"
                    scripts/docker09.sh "$tag"
                '''
            }
        }
    }
}
