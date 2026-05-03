class PyMorphApp {
    constructor() {
        this.currentProject = null;
        this.init();
    }

    init() {
        this.bindEvents();
        this.setupFeatureTags();
    }

    bindEvents() {
        const generateBtn = document.getElementById('generateBtn');
        const newProjectBtn = document.getElementById('newProjectBtn');
        const downloadBtn = document.getElementById('downloadBtn');

        generateBtn.addEventListener('click', () => this.generateProject());
        newProjectBtn.addEventListener('click', () => this.resetForm());
        downloadBtn.addEventListener('click', () => this.downloadProject());
    }

    setupFeatureTags() {
        const tagBtns = document.querySelectorAll('.tag-btn');
        const descriptionInput = document.getElementById('description');

        tagBtns.forEach(btn => {
            btn.addEventListener('click', () => {
                const feature = btn.dataset.feature;
                const currentText = descriptionInput.value.trim();
                
                if (currentText) {
                    descriptionInput.value = currentText + '，' + feature;
                } else {
                    descriptionInput.value = '需要' + feature;
                }
                
                descriptionInput.focus();
            });
        });
    }

    async generateProject() {
        const projectName = document.getElementById('projectName').value.trim();
        const framework = document.getElementById('framework').value;
        const description = document.getElementById('description').value.trim();

        if (!description) {
            this.showError('请输入项目描述');
            return;
        }

        if (!projectName) {
            this.showError('请输入项目名称');
            return;
        }

        const generateBtn = document.getElementById('generateBtn');
        generateBtn.disabled = true;
        this.hideError();

        try {
            const response = await fetch('/api/intent/parse', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    description: description,
                    project_name: projectName,
                    framework: framework || null
                })
            });

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.detail || '请求失败');
            }

            const data = await response.json();
            this.currentProject = data;
            this.displayResults(data);

        } catch (error) {
            console.error('Error:', error);
            this.showError(error.message || '生成项目时发生错误');
        } finally {
            generateBtn.disabled = false;
        }
    }

    displayResults(data) {
        const outputSection = document.getElementById('outputSection');
        outputSection.style.display = 'block';

        const summaryDiv = document.getElementById('resultSummary');
        summaryDiv.textContent = data.summary;

        this.buildFileTree(data.files);
        this.displayDependencies(data.dependencies);
        this.displayNextSteps(data.next_steps);

        document.getElementById('downloadBtn').style.display = 'inline-block';

        outputSection.scrollIntoView({ behavior: 'smooth' });
    }

    buildFileTree(files) {
        const fileTree = document.getElementById('fileTree');
        fileTree.innerHTML = '';

        files.sort((a, b) => {
            const depthA = (a.path.match(/\//g) || []).length;
            const depthB = (b.path.match(/\//g) || []).length;
            
            if (depthA !== depthB) return depthA - depthB;
            return a.path.localeCompare(b.path);
        });

        files.forEach((file, index) => {
            const fileItem = document.createElement('div');
            fileItem.className = 'file-item';
            fileItem.dataset.index = index;

            const icon = this.getFileIcon(file.path);
            fileItem.innerHTML = `<span class="file-icon">${icon}</span>${file.path}`;

            fileItem.addEventListener('click', () => {
                document.querySelectorAll('.file-item').forEach(item => {
                    item.classList.remove('selected');
                });
                fileItem.classList.add('selected');
                this.displayFileContent(file);
            });

            fileTree.appendChild(fileItem);
        });
    }

    getFileIcon(filePath) {
        const ext = filePath.split('.').pop().toLowerCase();
        
        if (filePath.includes('/')) {
            return '📁';
        }
        
        const iconMap = {
            'py': '🐍',
            'js': '📜',
            'html': '🌐',
            'css': '🎨',
            'json': '📋',
            'md': '📝',
            'txt': '📄',
            'env': '🔐',
            'gitignore': '🚫',
        };

        return iconMap[ext] || iconMap[filePath.toLowerCase()] || '📄';
    }

    displayFileContent(file) {
        const contentSection = document.getElementById('fileContentSection');
        contentSection.style.display = 'block';

        document.getElementById('currentFileName').textContent = file.path;
        document.getElementById('fileContent').textContent = file.content;
        
        const descriptionDiv = document.getElementById('fileDescription');
        descriptionDiv.textContent = file.description || '';
        descriptionDiv.style.display = file.description ? 'block' : 'none';
    }

    displayDependencies(dependencies) {
        const section = document.getElementById('dependenciesSection');
        const list = document.getElementById('dependenciesList');

        if (dependencies && dependencies.length > 0) {
            section.style.display = 'block';
            list.innerHTML = dependencies.map(dep => 
                `<span class="dependency-tag">${dep}</span>`
            ).join('');
        } else {
            section.style.display = 'none';
        }
    }

    displayNextSteps(steps) {
        const section = document.getElementById('nextStepsSection');
        const list = document.getElementById('stepsList');

        if (steps && steps.length > 0) {
            section.style.display = 'block';
            list.innerHTML = steps.map(step => `<li>${step}</li>`).join('');
        } else {
            section.style.display = 'none';
        }
    }

    showError(message) {
        const errorSection = document.getElementById('errorSection');
        const errorText = document.getElementById('errorText');
        const outputSection = document.getElementById('outputSection');

        errorText.textContent = message;
        errorSection.style.display = 'block';
        outputSection.style.display = 'none';

        errorSection.scrollIntoView({ behavior: 'smooth' });
    }

    hideError() {
        const errorSection = document.getElementById('errorSection');
        errorSection.style.display = 'none';
    }

    resetForm() {
        document.getElementById('description').value = '';
        document.getElementById('projectName').value = 'my_project';
        document.getElementById('framework').value = '';

        document.getElementById('outputSection').style.display = 'none';
        document.getElementById('errorSection').style.display = 'none';
        
        this.currentProject = null;
        
        document.getElementById('inputSection').scrollIntoView({ behavior: 'smooth' });
    }

    downloadProject() {
        if (!this.currentProject) {
            this.showError('没有可下载的项目');
            return;
        }

        alert('下载功能开发中。当前项目文件已生成，您可以手动复制代码到您的项目中。');
        
        console.log('Project data for download:', this.currentProject);
    }
}

document.addEventListener('DOMContentLoaded', () => {
    new PyMorphApp();
});
