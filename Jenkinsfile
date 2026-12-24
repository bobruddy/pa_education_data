pipeline {
    agent { label 'education' }
    options {
        disableConcurrentBuilds(abortPrevious: true)
    }
    triggers {
        // After production pde-refined H 7. Timer republishes the site only.
        cron('H 9 * * *')
    }
    stages {
        stage('decide') {
            steps {
                script {
                    def timed = !currentBuild.getBuildCauses('hudson.triggers.TimerTrigger$TimerTriggerCause').isEmpty()
                    env.TIMED_BUILD = timed ? '1' : '0'
                    env.DO_SITE_BUILD = '1'
                    echo "timed=${timed} DO_SITE_BUILD=${env.DO_SITE_BUILD}"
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
                    chmod +x scripts/docker09.sh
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
